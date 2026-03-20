"""
app/core/delivery/delivery_scheduler.py

Phase 11 — DeliveryScheduler

Enqueues delivery dispatch jobs into delivery_dispatch_jobs table.
Called by Scheduler.schedule() delivery branch.

Input:  execution_id, shop_id, dispatch_time, delivery_options, selected_type
Output: bool — True on success, False on failure

🔒 RULES:
- Never raises — returns False on all failures
- Serializes delivery_options to JSON here — not in Scheduler
- delivery_options must be a list — validated before insert
"""

import json
import logging
from app.core.delivery.delivery_dispatch_repository import DeliveryDispatchRepository

logger = logging.getLogger("delivery_scheduler")


class DeliveryScheduler:
    """
    Enqueues delivery dispatch jobs for DispatchWorker to process.

    DeliverySelector runs at dispatch time — not here.
    Only delivery_options and selected_type stored for worker use.
    """

    def __init__(self, delivery_dispatch_repository: DeliveryDispatchRepository):
        self._repository = delivery_dispatch_repository

    def enqueue_dispatch(
        self,
        execution_id: str,
        shop_id: str,
        dispatch_time: float,
        delivery_options: list,
        selected_type: str,
    ) -> bool:
        """
        Serialize delivery_options and enqueue dispatch job.

        Args:
            execution_id:     Execution identifier
            shop_id:          Shop identifier
            dispatch_time:    Unix timestamp — when to dispatch
            delivery_options: List of delivery option dicts
            selected_type:    Informational — worker re-runs DeliverySelector at dispatch time

        Returns:
            True on success, False on failure

        Never raises.
        """
        try:
            if not isinstance(delivery_options, list):
                logger.warning(
                    "delivery_scheduler: delivery_options must be list execution_id=%s",
                    execution_id
                )
                return False

            delivery_options_json = json.dumps(delivery_options)

            success = self._repository.enqueue(
                execution_id=execution_id,
                shop_id=shop_id,
                dispatch_time=dispatch_time,
                delivery_options_json=delivery_options_json,
                selected_type=selected_type,
            )

            if success:
                logger.info(
                    "delivery_scheduler: enqueued execution_id=%s dispatch_time=%s type=%s",
                    execution_id, dispatch_time, selected_type
                )
            else:
                logger.warning(
                    "delivery_scheduler: enqueue failed execution_id=%s",
                    execution_id
                )

            return success

        except Exception as e:
            logger.warning(
                "delivery_scheduler: enqueue_dispatch failed execution_id=%s: %s",
                execution_id, str(e)
            )
            return False