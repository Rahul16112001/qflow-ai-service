"""
Execution Recovery Service.

Phase 8 — Crash Resilience.

Single responsibility:
    Detect stale INITIATED executions and mark them FAILED.

🔒 RECOVERY SEMANTICS (Phase 8.1 spec):
    Stale execution = lifecycle_status == INITIATED
                      AND execution_started_at is not None
                      AND now - execution_started_at > timeout_seconds

    Recovery action (per stale identity):
        1. set_lifecycle_status(FAILED)  — terminal first
        2. set_execution_started_at(None)  — clear stale timestamp
        3. Do NOT increment attempt
        4. Do NOT modify state/phase
        5. Do NOT modify slots
        6. Do NOT auto-retry

🔒 RACE SAFETY:
    Recovery may race with a legitimate callback completing execution.
    If callback sets SUCCESS between scan and mutation, set_lifecycle_status
    will raise ValueError (invalid transition SUCCESS → FAILED).
    Caught and skipped — callback result takes precedence.

🔒 DESIGN:
    - Dependency-injected repository — testable without patching
    - No orchestrator involvement
    - No retry logic
    - No background scheduling (Phase 9+)
    - Returns count of recovered executions for caller visibility
    - get_stale_executions is repository-owned — service never inspects raw context
"""

from app.core.context.context_repository import ContextRepository
from app.core.execution.execution_models import ExecutionLifecycleStatus


class ExecutionRecoveryService:
    """
    Scans for stale INITIATED executions and marks them FAILED.

    Guarantees no execution remains permanently stuck in INITIATED
    after a crash or ungraceful shutdown.
    """

    def __init__(self, context_repository: ContextRepository):
        """
        Args:
            context_repository: Repository instance to scan and mutate.
                Injected for testability — no global import.
        """
        self.context_repository = context_repository

    def scan_and_recover(self, timeout_seconds: int) -> int:
        """
        Scan for stale executions and mark each FAILED.

        Args:
            timeout_seconds: Executions older than this are considered stale.

        Returns:
            Count of recovered (marked FAILED) executions.
            Does not count skipped races.
        """
        stale = self.context_repository.get_stale_executions(timeout_seconds)
        recovered = 0

        for identity in stale:
            try:
                # 🔒 RECOVERY ORDER:
                # 1. Mark FAILED — lifecycle is now terminal
                # 2. Clear started_at — removes stale timestamp
                # Attempt, state, phase, slots untouched.
                self.context_repository.set_lifecycle_status(
                    identity, ExecutionLifecycleStatus.FAILED
                )
                self.context_repository.set_execution_started_at(identity, None)
                recovered += 1
            except ValueError:
                # Lifecycle already transitioned (e.g. callback set SUCCESS
                # between scan and mutation). Callback result takes precedence.
                continue

        return recovered