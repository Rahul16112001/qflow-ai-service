"""
app/core/scheduling/eta_recalculation_engine.py

Phase 8.5 — ETARecalculationEngine

Recalculates expected_finish for affected queue entries after a
queue shift (removal or completion).

Input:  shop_id, changed_position, shop_capabilities
Output: list of updated entries with old and new expected_finish

🔒 RULES:
- Never raises
- Uses existing SlotAllocator — no new slot math
- Uses existing QueueRepository methods — no new DB calls
- Pure recalculation — only side effect is SQLite update
"""

import logging
from app.core.queue.queue_repository import queue_repository
from app.core.scheduling.slot_allocator import allocate_slot
from app.core.scheduling.delay_detector import detect_delay

logger = logging.getLogger("eta_recalculation_engine")


class ETARecalculationEngine:
    """
    Recalculates ETAs for affected queue entries after queue shift.

    Injected into order_update.py at bootstrap.
    Uses SlotAllocator and QueueRepository — no new dependencies.
    """

    def recalculate(
        self,
        shop_id: str,
        changed_position: int,
        shop_capabilities: dict,
    ) -> list:
        """
        Recalculate expected_finish for entries affected by queue shift.

        Args:
            shop_id:            Shop identifier
            changed_position:   Position of removed/completed entry
            shop_capabilities:  Shop capability dict

        Returns:
            List of dicts — one per affected entry:
            {
                "execution_id":        str,
                "old_expected_finish": float,
                "new_expected_finish": float,
                "delayed":             bool,
                "delay_seconds":       float
            }

        Never raises — failures return empty list.
        """
        try:
            # ── 1. Load all remaining entries for shop ────────────────────────

            all_entries = queue_repository.load_by_shop(shop_id)

            if not all_entries:
                return []

            # ── 2. Filter affected entries (position > changed_position) ──────

            affected = [
                e for e in all_entries
                if isinstance(e.get("position"), (int, float))
                and e["position"] > changed_position
            ]

            if not affected:
                return []

            # ── 3. Get parallel_capacity from capabilities ────────────────────

            parallel_capacity = max(1, shop_capabilities.get("parallel_capacity", 1))

            # ── 4. Recalculate each affected entry ────────────────────────────

            results = []
            processed_entries = []  # entries already recalculated in this pass

            for entry in sorted(affected, key=lambda e: e.get("position", 0)):
                execution_id = entry.get("execution_id")
                old_expected_finish = entry.get("expected_finish")

                if not execution_id:
                    continue

                # target_ready_time — use existing expected_finish as target
                # if None — skip this entry, cannot recalculate without target
                if not isinstance(old_expected_finish, (int, float)):
                    continue

                # Use only entries already recalculated in this pass
                # Never read from original queue snapshot — guarantees sequential context
                prior_entries = processed_entries

                # Allocate new slot
                slot = allocate_slot(
                    shop_id=shop_id,
                    target_ready_time=old_expected_finish,
                    queue_entries=prior_entries,
                    parallel_capacity=parallel_capacity,
                )
                new_expected_finish = slot["expected_finish"]
                new_start_time = slot["start_time"]

                # ── 5. Persist updated schedule ───────────────────────────────

                queue_repository.update_schedule(
                    execution_id,
                    new_start_time,
                    new_expected_finish
                )

                # Update in-memory list — next iteration reads fresh values
                for e in all_entries:
                    if e.get("execution_id") == execution_id:
                        e["expected_finish"] = new_expected_finish
                        e["start_time"] = new_start_time
                        break

                # Add to processed context — next entry uses updated state
                processed_entries.append({
                    **entry,
                    "expected_finish": new_expected_finish,
                    "start_time": new_start_time,
                })

                # ── 6. Detect delay ───────────────────────────────────────────

                delay_result = detect_delay(
                    old_expected_finish=old_expected_finish,
                    new_expected_finish=new_expected_finish,
                )

                results.append({
                    "execution_id": execution_id,
                    "old_expected_finish": old_expected_finish,
                    "new_expected_finish": new_expected_finish,
                    "delayed": delay_result["delayed"],
                    "delay_seconds": delay_result["delay_seconds"],
                })

            return results

        except Exception as e:
            logger.warning(
                "eta_recalculation_engine: recalculate failed shop_id=%s: %s",
                shop_id, str(e)
            )
            return []
