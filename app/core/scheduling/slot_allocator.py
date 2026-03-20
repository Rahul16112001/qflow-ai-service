"""
app/core/scheduling/slot_allocator.py

Phase 8.3 — SlotAllocator

Pure scheduling logic. No I/O. No HTTP. No DB reads.
Input:  shop_id, target_ready_time, queue_entries list, parallel_capacity int
Output: dict with start_time and expected_finish

🔒 RULES:
- Never raises
- Uses time_service.now().timestamp() — never time.time()
- parallel_capacity minimum is 1
- queue_entries may be empty
- expected_finish in entries may be None — skip those
- expected_finish floor: never earlier than now + 5 minutes
"""

import logging
from app.core.time.time_service import time_service

logger = logging.getLogger("slot_allocator")

MIN_FINISH_BUFFER_SECONDS = 5 * 60   # 5 minutes floor
DEFAULT_FALLBACK_SECONDS  = 15 * 60  # 15 minutes safe default


def allocate_slot(
    shop_id: str,
    target_ready_time: float,
    queue_entries: list,
    parallel_capacity: int,
) -> dict:
    """
    Compute start_time and expected_finish for an incoming order.

    Args:
        shop_id:           Shop identifier (used for logging only)
        target_ready_time: Unix timestamp — when order should be ready
        queue_entries:     Current active queue entries for this shop
        parallel_capacity: How many orders kitchen handles simultaneously

    Returns:
        {
            "start_time":      float,  # unix timestamp
            "expected_finish": float   # unix timestamp
        }

    Never raises — failures return now + 15 min as safe default.
    """
    try:
        now = time_service.now().timestamp()

        # ── 0. Guard target_ready_time ────────────────────────────────────────
        if not isinstance(target_ready_time, (int, float)):
            target_ready_time = now + DEFAULT_FALLBACK_SECONDS

        # ── 1. Clamp parallel_capacity minimum to 1 ──────────────────────────

        capacity = max(1, parallel_capacity)

        # ── 2. Filter valid entries (skip None expected_finish) ───────────────

        valid_entries = [
            e for e in (queue_entries or [])
            if isinstance(e, dict) and e.get("expected_finish") is not None
        ]

        queue_depth = len(valid_entries)

        # ── 3. Compute start_time and expected_finish ─────────────────────────

        if queue_depth < capacity:
            # Kitchen has free capacity — start immediately
            start_time = now
            prep_window = max(MIN_FINISH_BUFFER_SECONDS, target_ready_time - start_time)
            expected_finish = start_time + prep_window

        else:
            # Kitchen is full — find earliest expected_finish among active entries
            finish_values = [
                e["expected_finish"]
                for e in valid_entries
                if isinstance(e.get("expected_finish"), (int, float))
            ]
            earliest_finish = min(finish_values) if finish_values else now
            start_time = earliest_finish
            prep_window = max(MIN_FINISH_BUFFER_SECONDS, target_ready_time - start_time)
            expected_finish = start_time + prep_window

        # ── 4. Clamp expected_finish floor to now + 5 minutes ────────────────

        expected_finish = max(expected_finish, now + MIN_FINISH_BUFFER_SECONDS)

        # ── 5. Return result ──────────────────────────────────────────────────

        return {
            "start_time": start_time,
            "expected_finish": expected_finish,
        }

    except Exception as e:
        logger.warning(
            "slot_allocator: allocate_slot failed shop_id=%s: %s",
            shop_id, str(e)
        )

        # Safe default — start now, finish in 15 minutes
        now = time_service.now().timestamp()
        return {
            "start_time": now,
            "expected_finish": now + DEFAULT_FALLBACK_SECONDS,
        }
