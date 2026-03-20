#app/api/routes/order_update.py

import logging
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional
from enum import Enum
from app.api.dependencies.internal_auth import require_internal_key
from app.api.dependencies import get_orchestrator
from app.core.orchestrator.orchestrator import Orchestrator
from app.core.identity.user_identity import UserIdentity
from app.core.idempotency.processed_events import processed_events
from app.core.queue.queue_manager import queue_manager
from app.core.queue.queue_repository import queue_repository
from app.core.scheduling.eta_recalculation_engine import ETARecalculationEngine

eta_engine = ETARecalculationEngine()
"""  # noqa
Order Update Route — Phase 4

Receives restaurant accept/reject callbacks from Node.
Returns structured message text — Node owns all channel dispatch.

Permanent boundary:
  Node → POST /ai/order-update → Python AI
  Python AI → returns message text
  Node → sends to Telegram/WhatsApp/App/Web

Python AI is channel-agnostic. Never import Telegram, WhatsApp,
or any messaging SDK here. That responsibility belongs to Node.
"""

logger = logging.getLogger("order_update")

router = APIRouter()


class OrderStatusUpdate(str, Enum):
    ACCEPTED = "ACCEPTED"
    REJECTED = "REJECTED"
    PREPARING = "PREPARING"
    READY = "READY"
    OUT_FOR_DELIVERY = "OUT_FOR_DELIVERY"
    DELIVERED = "DELIVERED"
    CANCELLED = "CANCELLED"


class OrderUpdateRequest(BaseModel):
    tenant_id: str
    user_id: str
    execution_id: Optional[str] = None
    status: OrderStatusUpdate
    prep_time: Optional[int] = None
    reason: Optional[str] = None
    event_id: Optional[str] = None
    shop_id: Optional[str] = None

    @property
    def resolved_shop_id(self) -> str:
        """shop_id if provided, falls back to tenant_id."""
        return self.shop_id or self.tenant_id


class OrderUpdateResponse(BaseModel):
    success: bool
    message: str
    action: str


@router.post(
    "/order-update",
    response_model=OrderUpdateResponse,
    dependencies=[Depends(require_internal_key)],
)
def post_order_update(
    body: OrderUpdateRequest,
    orchestrator: Orchestrator = Depends(get_orchestrator)
):
    logger.info(
        "order.update.received",
        extra={
            "execution_id": body.execution_id,
            "tenant_id": body.tenant_id,
            "status": body.status,
        },
    )

    # Idempotency guard — skip duplicate events
    event_id = getattr(body, "event_id", None)
    if event_id:
        if not processed_events.insert(event_id, body.execution_id):
            return OrderUpdateResponse(
                success=True,
                message="duplicate",
                action="DUPLICATE_EVENT"
            )

    if body.status == OrderStatusUpdate.REJECTED and not body.reason:
        raise HTTPException(
            status_code=422,
            detail="reason is required when status is REJECTED",
        )
    
    if body.status == OrderStatusUpdate.REJECTED:
        identity = UserIdentity(
            tenant_id=body.tenant_id,
            user_id=body.user_id
        )
        # Store rejection context before finalizing
        # Recovery reads these after state returns to IDLE
        from app.core.context.context_provider import context_repository
        context_repository.set_meta(identity, "rejection_reason", body.reason)
        context_repository.set_meta(identity, "rejected_shop_id", body.tenant_id)
        orchestrator.finalize_execution(
            identity,
            body.execution_id,
            "REJECTED"
        )
        # Phase 8.4 — remove from queue on rejection
        if body.execution_id:
            entry = queue_repository.get(body.execution_id)
            if entry and entry.get("position") is not None:
                changed_position = entry["position"]
                removed = queue_manager.remove(body.resolved_shop_id, body.execution_id)
                if not removed:
                    logger.warning(
                        "order_update: queue remove failed execution_id=%s shop_id=%s",
                        body.execution_id, body.resolved_shop_id
                    )
                else:
                    # Phase 8.5 — recalculate affected ETAs
                    if orchestrator.shop_capability_service is not None:
                        capabilities = orchestrator.shop_capability_service.get(body.resolved_shop_id)
                        updates = eta_engine.recalculate(body.resolved_shop_id, changed_position, capabilities)
                        for update in updates:
                            if update["delayed"]:
                                logger.info(
                                    "eta_recalculation: delay detected execution_id=%s delay_seconds=%.1f",
                                    update["execution_id"], update["delay_seconds"]
                                )
            else:
                # entry not in queue — remove anyway, skip recalculation
                queue_manager.remove(body.resolved_shop_id, body.execution_id)
        else:
            logger.warning(
                "order_update: ORDER_REJECTED received without execution_id shop_id=%s",
                body.resolved_shop_id
            )
        # Always run recovery regardless of queue result
        orchestrator.trigger_recovery(identity, reason=body.reason)
        
    if body.status == OrderStatusUpdate.ACCEPTED:
        prep_text = f"{body.prep_time} min" if body.prep_time is not None else "20-25 min"
        message = (
            f"Restaurant ne aapka order accept kar liya! 👨‍🍳\n"
            f"Aapka khana {prep_text} mein ready hoga. 🍽️"
        )
        action = "ORDER_ACCEPTED"

    elif body.status == OrderStatusUpdate.PREPARING:
        message = (
            f"Aapka khana ab ban raha hai! 🍳\n"
            f"Thoda wait karein — almost ready hoga."
        )
        action = "ORDER_PREPARING"

    elif body.status == OrderStatusUpdate.READY:
        # Phase 8.4 — complete queue entry on ready
        if body.execution_id:
            entry = queue_repository.get(body.execution_id)
            if entry and entry.get("position") is not None:
                changed_position = entry["position"]
                completed = queue_manager.complete(body.resolved_shop_id, body.execution_id)
                if not completed:
                    logger.warning(
                        "order_update: queue complete failed execution_id=%s shop_id=%s",
                        body.execution_id, body.resolved_shop_id
                    )
                    raise HTTPException(status_code=500, detail="Queue complete failed")
                # Phase 8.5 — recalculate affected ETAs (success path only)
                if orchestrator.shop_capability_service is not None:
                    capabilities = orchestrator.shop_capability_service.get(body.resolved_shop_id)
                    updates = eta_engine.recalculate(body.resolved_shop_id, changed_position, capabilities)
                    for update in updates:
                        if update["delayed"]:
                            logger.info(
                                "eta_recalculation: delay detected execution_id=%s delay_seconds=%.1f",
                                update["execution_id"], update["delay_seconds"]
                            )
            else:
                # entry not in queue — complete anyway, log if fails
                queue_manager.complete(body.resolved_shop_id, body.execution_id)
        else:
            logger.warning(
                "order_update: ORDER_READY received without execution_id shop_id=%s",
                body.resolved_shop_id
            )
        message = (
            f"Aapka order ready ho gaya hai! 🎉"
        )
        action = "ORDER_READY"

    elif body.status == OrderStatusUpdate.OUT_FOR_DELIVERY:
        message = (
            f"Aapka order raste mein hai! 📍\n"
            f"Rider 10-15 min mein pahunch jayega."
        )
        action = "ORDER_OUT_FOR_DELIVERY"

    elif body.status == OrderStatusUpdate.DELIVERED:
        message = (
            f"Order deliver ho gaya! 😄\n"
            f"Khana enjoy karein. Dobara order karne ke liye hum hamesha yahan hain. 🙌"
        )
        action = "ORDER_DELIVERED"

    elif body.status == OrderStatusUpdate.REJECTED:
        message = (
            f"Restaurant ne order accept nahi kiya. 😔\n"
            f"Reason: {body.reason}\n"
            f"Kya main koi aur option dhundhu? 🔍"
        )
        action = "ORDER_REJECTED"

    elif body.status == OrderStatusUpdate.CANCELLED:
        # Phase 8.4 — remove from queue on cancellation
        if body.execution_id:
            entry = queue_repository.get(body.execution_id)
            if entry and entry.get("position") is not None:
                changed_position = entry["position"]
                removed = queue_manager.remove(body.resolved_shop_id, body.execution_id)
                if not removed:
                    logger.warning(
                        "order_update: queue remove failed execution_id=%s shop_id=%s",
                        body.execution_id, body.resolved_shop_id
                    )
                else:
                    # Phase 8.5 — recalculate affected ETAs
                    if orchestrator.shop_capability_service is not None:
                        capabilities = orchestrator.shop_capability_service.get(body.resolved_shop_id)
                        updates = eta_engine.recalculate(body.resolved_shop_id, changed_position, capabilities)
                        for update in updates:
                            if update["delayed"]:
                                logger.info(
                                    "eta_recalculation: delay detected execution_id=%s delay_seconds=%.1f",
                                    update["execution_id"], update["delay_seconds"]
                                )
            else:
                # entry not in queue — remove anyway, skip recalculation
                queue_manager.remove(body.resolved_shop_id, body.execution_id)
        else:
            logger.warning(
                "order_update: ORDER_CANCELLED received without execution_id shop_id=%s",
                body.resolved_shop_id
            )
        message = (
            f"Aapka order cancel ho gaya hai. 😔\n"
            f"Kya main dobara order karne mein madad karun? 🔍"
        )
        action = "ORDER_CANCELLED"

    else:
        message = "Order status update mila."
        action = "ORDER_STATUS_UPDATED"

    return OrderUpdateResponse(
        success=True,
        message=message,
        action=action,
    )