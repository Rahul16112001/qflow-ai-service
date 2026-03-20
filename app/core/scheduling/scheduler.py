"""
app/core/scheduling/scheduler.py

Phase 8.3 — Scheduler

Orchestrates OrderClassifier, SlotAllocator, ETAService,
QueueManager, ShopCapabilityService.

Single public method: schedule(execution_id, shop_id, slots)

🔒 RULES:
- Never raises — failures return status: "SCHEDULE_ERROR"
- Never reads DB directly except queue_repository.load_by_shop()
- No direct time calls — time flows through ETAService + OrderClassifier
- ShopCapabilityService and QueueManager injected via __init__
"""

import logging
from app.config import config
from app.core.queue.queue_repository import queue_repository
from app.core.scheduling.order_classifier import classify_order
from app.core.scheduling.slot_allocator import allocate_slot
from app.core.scheduling.eta_service import compute_eta
from app.core.delivery.delivery_selector import select_delivery_option
from app.core.delivery.dispatch_calculator import calculate_dispatch
from app.core.delivery.delivery_eta_service import compute_delivery_eta
from app.core.delivery.delivery_capability_service import check_delivery_capability
from app.core.delivery.geo_utils import compute_zone


logger = logging.getLogger("scheduler")

QUEUE_HARD_THRESHOLD = 1.0


class Scheduler:
    """
    Main scheduling orchestrator.

    Injected at bootstrap with:
    - shop_capability_service: ShopCapabilityService
    - queue_manager: QueueManager
    - delivery_scheduler: DeliveryScheduler (optional)
    - shop_location_adapter: ShopLocationAdapter (optional)
    - order_location_adapter: OrderLocationAdapter (optional)
    """

    def __init__(
        self,
        shop_capability_service,
        queue_manager,
        delivery_scheduler=None,
        shop_location_adapter=None,
        order_location_adapter=None,
        execution_trace_service=None,
    ):
        """
        Args:
            shop_capability_service: ShopCapabilityService instance
            queue_manager:           QueueManager instance
        """
        self.shop_capability_service = shop_capability_service
        self.queue_manager = queue_manager
        self.delivery_scheduler = delivery_scheduler
        self.shop_location_adapter = shop_location_adapter
        self.order_location_adapter = order_location_adapter
        self.execution_trace_service = execution_trace_service

    def schedule(self, execution_id: str, shop_id: str, slots: dict) -> dict:
        """
        Schedule an order and return ETA.

        Flow:
        1. Get shop capabilities
        2. Check queue depth — warn / reject / proceed
        3. Classify order via OrderClassifier
        4. Load queue entries via queue_repository
        5. Allocate slot via SlotAllocator
        6. Compute ETA via ETAService
        7. Persist via queue_manager.enqueue() + queue_repository.update_schedule()
        8. Return result dict

        Args:
            execution_id: Execution identifier
            shop_id:      Shop identifier
            slots:        Slot dict from orchestrator

        Returns:
            Result dict — always. Never raises.
        """
        try:
            # ── 1. Get shop capabilities ──────────────────────────────────────

            capabilities = self.shop_capability_service.get(shop_id)
            max_queue_length = capabilities.get(
                "max_queue_length", config.SCHEDULER_QUEUE_LIMIT
            )
            parallel_capacity = max(1, capabilities.get("parallel_capacity", 1))

            # ── 2. Check queue depth — overload policy ────────────────────────

            queue_entries = queue_repository.load_by_shop(shop_id)
            queue_depth = len(queue_entries)

            fill_ratio = queue_depth / max(1, max_queue_length)

            if fill_ratio >= QUEUE_HARD_THRESHOLD:
                logger.warning(
                    "scheduler: QUEUE_FULL shop_id=%s depth=%d max=%d",
                    shop_id, queue_depth, max_queue_length
                )
                return {
                    "status": "QUEUE_FULL",
                    "execution_id": execution_id,
                    "shop_id": shop_id,
                    "eta": None,
                    "warning": "QUEUE_FULL"
                }

            warning = None
            if fill_ratio >= config.QUEUE_WARN_THRESHOLD:
                warning = "QUEUE_BUSY"
                logger.info(
                    "scheduler: QUEUE_BUSY shop_id=%s fill=%.0f%%",
                    shop_id, fill_ratio * 100
                )

            # ── 3. Classify order ─────────────────────────────────────────────

            classification = classify_order(slots, capabilities, config)

            if isinstance(classification, dict) and self.execution_trace_service is not None:
                self.execution_trace_service.log_step(
                    execution_id=execution_id,
                    step="classification_result",
                    data={
                        "order_type": classification.get("order_type"),
                        "valid": classification.get("valid", True),
                        "reason": classification.get("reason"),
                    }
                )

            if not isinstance(classification, dict) or not classification.get("valid", True):
                logger.warning(
                    "scheduler: classification rejected execution_id=%s reason=%s",
                    execution_id,
                    classification.get("reason")
                )
                return {
                    "status": "INVALID_SCHEDULE_TIME",
                    "execution_id": execution_id,
                    "shop_id": shop_id,
                    "eta": None,
                    "warning": classification.get("reason"),
                }

            order_type = classification["order_type"]
            target_ready_time = classification["target_ready_time"]

            # ── 4. Allocate slot ──────────────────────────────────────────────

            slot = allocate_slot(
                shop_id=shop_id,
                target_ready_time=target_ready_time,
                queue_entries=queue_entries,
                parallel_capacity=parallel_capacity,
            )
            start_time = slot["start_time"]
            expected_finish = slot["expected_finish"]

            if self.execution_trace_service is not None:
                self.execution_trace_service.log_step(
                    execution_id=execution_id,
                    step="slot_allocated",
                    data={
                        "start_time": start_time,
                        "expected_finish": expected_finish,
                        "order_type": order_type,
                    }
                )

            # ── 5. Compute ETA ────────────────────────────────────────────────

            eta = compute_eta(expected_finish)

            # ── 6. Persist ────────────────────────────────────────────────────

            # DEBT: position computed from snapshot — concurrent orders may collide
            # Full atomic position assignment deferred to Phase 9
            position = queue_depth + 1
            enqueued = self.queue_manager.enqueue(shop_id, execution_id, position)
            if not enqueued:
                logger.warning(
                    "scheduler: enqueue failed execution_id=%s", execution_id
                )
                return {
                    "status": "SCHEDULE_ERROR",
                    "execution_id": execution_id,
                    "shop_id": shop_id,
                    "eta": None,
                    "warning": None
                }

            # ── 6. Persist schedule ───────────────────────────────────────────

            queue_repository.update_schedule(execution_id, start_time, expected_finish)
            show_order_time = None  # computed in DELIVERY branch if scheduled_time present
            scheduled_time = slots.get("scheduled_time")

            # ── 8. Delivery dispatch (additive — DELIVERY orders only) ───────────────

            if order_type == "DELIVERY":
                try:
                    # ── 8.1 Fetch shop + order coordinates ───────────────────────────
                    shop_location = None
                    if self.shop_location_adapter:
                        shop_location = self.shop_location_adapter.get_location(shop_id)

                    order_id = slots.get("order_id")
                    order_location = None
                    if self.order_location_adapter and order_id:
                        order_location = self.order_location_adapter.get_location(order_id)

                    shop_lat = shop_location["lat"] if shop_location else None
                    shop_lng = shop_location["lng"] if shop_location else None
                    user_lat = order_location["deliveryLat"] if order_location else None
                    user_lng = order_location["deliveryLng"] if order_location else None
                    if shop_lat is None or shop_lng is None or user_lat is None or user_lng is None:
                        logger.warning(
                            "scheduler: missing coordinates execution_id=%s shop=%s user=%s",
                            execution_id,
                            shop_location,
                            order_location,
                        )
                        return {
                            "status": "SCHEDULE_ERROR",
                            "execution_id": execution_id,
                            "shop_id": shop_id,
                            "eta": None,
                            "warning": "missing coordinates",
                        }

                    if user_lat and user_lng:
                        service_zone = compute_zone(user_lat, user_lng)
                    else:
                        logger.warning(
                            "scheduler: user coordinates missing — using DEFAULT zone execution_id=%s",
                            execution_id
                        )
                        service_zone = "DEFAULT"

                    # ── 8.2 Check delivery capability ─────────────────────────────────
                    capability = check_delivery_capability(
                        shop_id=shop_id,
                        shop_lat=shop_lat,
                        shop_lng=shop_lng,
                        user_lat=user_lat,
                        user_lng=user_lng,
                        service_zone=service_zone,
                    )
                    if not capability.get("deliverable"):
                        logger.warning(
                            "scheduler: not deliverable execution_id=%s reason=%s",
                            execution_id, capability.get("reason")
                        )
                        return {
                            "status": "NOT_DELIVERABLE",
                            "execution_id": execution_id,
                            "shop_id": shop_id,
                            "eta": None,
                            "warning": capability.get("reason"),
                        }

                    delivery_options = capability.get("delivery_options", [])

                    # ── 8.3 Select delivery option ────────────────────────────────────
                    selected = select_delivery_option(delivery_options)
                    if not selected:
                        logger.warning(
                            "scheduler: select_delivery_option returned None execution_id=%s",
                            execution_id
                        )
                        return {
                            "status": "SCHEDULE_ERROR",
                            "execution_id": execution_id,
                            "shop_id": shop_id,
                            "eta": None,
                            "warning": "no delivery option selected",
                        }

                    # ── 8.3 Extract fields — type from selected, location from slots ──
                    delivery_type = selected["type"]
                    travel_time_minutes = selected["estimated_eta_minutes"]
                    # Phase 10 — compute show_order_time for scheduled delivery
                    prep_seconds = classification.get("prep_time_minutes", 0) * 60
                    travel_seconds = travel_time_minutes * 60
                    show_order_time = (
                        scheduled_time - (prep_seconds + travel_seconds)
                        if scheduled_time is not None
                        else None
                    )
                    # shop_lat, shop_lng, service_zone resolved via adapters in 8.1

                    # ── 8.4 Calculate dispatch time ───────────────────────────────────
                    dispatch_result = calculate_dispatch(expected_finish, travel_time_minutes)
                    dispatch_time = dispatch_result["dispatch_time"]

                    # ── 8.5 Compute delivery ETA ──────────────────────────────────────
                    delivery_eta = compute_delivery_eta(expected_finish, travel_time_minutes)

                    # ── 8.6 Enqueue dispatch job ──────────────────────────────────────
                    if not self.delivery_scheduler:
                        logger.warning(
                            "scheduler: delivery_scheduler not configured execution_id=%s",
                            execution_id
                        )
                        return {
                            "status": "SCHEDULE_ERROR",
                            "execution_id": execution_id,
                            "shop_id": shop_id,
                            "eta": None,
                            "warning": "delivery_scheduler not configured",
                        }

                    enqueued = self.delivery_scheduler.enqueue_dispatch(
                        execution_id=execution_id,
                        shop_id=shop_id,
                        dispatch_time=dispatch_time,
                        delivery_options=delivery_options,
                        selected_type=delivery_type,
                    )
                    if self.execution_trace_service is not None:
                        self.execution_trace_service.log_step(
                            execution_id=execution_id,
                            step="dispatch_enqueued",
                            data={
                                "enqueued": enqueued,
                                "dispatch_time": dispatch_time,
                                "delivery_type": delivery_type,
                            }
                        )
                    if not enqueued:
                        logger.warning(
                            "scheduler: enqueue_dispatch failed execution_id=%s",
                            execution_id
                        )
                        return {
                            "status": "SCHEDULE_ERROR",
                            "execution_id": execution_id,
                            "shop_id": shop_id,
                            "eta": None,
                            "warning": "dispatch enqueue failed",
                        }

                    # ── 8.7 Return result ─────────────────────────────────────────────
                    return {
                        "status": "SCHEDULED",
                        "execution_id": execution_id,
                        "shop_id": shop_id,
                        "order_type": order_type,
                        "eta": delivery_eta["eta_range"],
                        "dispatch_time": dispatch_time,
                        "dispatch_status": "QUEUED",
                        "start_time": start_time,
                        "expected_finish": expected_finish,
                        "warning": warning,
                    }

                except Exception as e:
                    logger.warning(
                        "scheduler: delivery branch failed execution_id=%s: %s",
                        execution_id, str(e)
                    )
                    return {
                        "status": "SCHEDULE_ERROR",
                        "execution_id": execution_id,
                        "shop_id": shop_id,
                        "eta": None,
                        "warning": None,
                    }

            # ── 7. Persist target_ready_time + show_order_time ───────────────

            target_ready_time = classification["target_ready_time"]
            queue_repository.update_target_ready_time(
                execution_id,
                target_ready_time=target_ready_time,
                show_order_time=show_order_time,
            )

            # ── 8. Return result ──────────────────────────────────────────────

            return {
                "status": "SCHEDULED",
                "execution_id": execution_id,
                "shop_id": shop_id,
                "order_type": order_type,
                "eta": eta,
                "start_time": start_time,
                "expected_finish": expected_finish,
                "warning": warning
            }

        except Exception as e:
            logger.warning(
                "scheduler: schedule failed execution_id=%s shop_id=%s: %s",
                execution_id, shop_id, str(e)
            )
            return {
                "status": "SCHEDULE_ERROR",
                "execution_id": execution_id,
                "shop_id": shop_id,
                "eta": None,
                "warning": None
            }