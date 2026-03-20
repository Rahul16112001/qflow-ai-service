# app/api/routes/internal_memory.py

import uuid
import logging
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from typing import Optional, List
from app.api.dependencies.internal_auth import require_internal_key

logger = logging.getLogger("internal_memory")

router = APIRouter()


class BehaviorItem(BaseModel):
    name: str
    quantity: Optional[int] = 1
    price: Optional[float] = 0.0


class BehaviorMemoryRequest(BaseModel):
    user_id: str
    shop_id: str
    items: List[BehaviorItem]
    created_at: Optional[str] = None


@router.post(
    "/memory/behavior",
    dependencies=[Depends(require_internal_key)],
)
def post_behavior_memory(body: BehaviorMemoryRequest):
    try:
        from app.core.memory.memory_repository import memory_repository

        if memory_repository is None:
            logger.warning("internal_memory: memory_repository not available")
            return {"ok": False}

        order_id = str(uuid.uuid4())
        items = [i.model_dump() for i in body.items]
        total = sum(
            (i.price or 0.0) * (i.quantity or 1)
            for i in body.items
        )

        memory_repository.save_order(
            user_id=body.user_id,
            order_id=order_id,
            shop_id=body.shop_id,
            items=items,
            total=total,
        )

        logger.info(
            "internal_memory: saved order user_id=%s shop_id=%s items=%d total=%.2f",
            body.user_id, body.shop_id, len(items), total,
        )

        return {"ok": True}

    except Exception as e:
        logger.error("internal_memory: failed user_id=%s error=%s",
                     body.user_id, str(e))
        return {"ok": False}