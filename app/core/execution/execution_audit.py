"""
Execution Audit Module
Layer 4 — Execution Observability

Tracks execution outcomes in-memory.
Single source of truth inside AI for execution lifecycle.

🔒 RULES:
- No DB dependency
- No orchestrator import
- No context mutation
- Append-only registry
- Thread-safe via lock
"""

import time
import threading
from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass
class ExecutionAuditRecord:
    execution_id: str
    tenant_id: str
    user_id: str
    status: str           # "SUCCESS" | "FAILURE"
    timestamp: float = field(default_factory=time.time)


class ExecutionAuditRegistry:
    """
    In-memory audit registry.
    Append-only. Thread-safe.
    """

    def __init__(self):
        self._records: Dict[str, ExecutionAuditRecord] = {}
        self._lock = threading.Lock()

    def record(
        self,
        execution_id: str,
        tenant_id: str,
        user_id: str,
        status: str
    ) -> ExecutionAuditRecord:
        """
        Record an execution outcome.
        If execution_id already exists, log warning and skip.
        """
        with self._lock:
            if execution_id in self._records:
                print(f"⚠️ Stale execution callback ignored: {execution_id}")
                return self._records[execution_id]

            record = ExecutionAuditRecord(
                execution_id=execution_id,
                tenant_id=tenant_id,
                user_id=user_id,
                status=status
            )
            self._records[execution_id] = record
            print(f"📋 ExecutionAudit: {status} | execution_id={execution_id} | tenant={tenant_id} | user={user_id}")
            return record

    def get(self, execution_id: str) -> Optional[ExecutionAuditRecord]:
        with self._lock:
            return self._records.get(execution_id)

    def get_by_tenant(self, tenant_id: str) -> List[ExecutionAuditRecord]:
        with self._lock:
            return [r for r in self._records.values() if r.tenant_id == tenant_id]

    def is_duplicate(self, execution_id: str) -> bool:
        with self._lock:
            return execution_id in self._records


# Singleton
execution_audit = ExecutionAuditRegistry()

__all__ = ["ExecutionAuditRecord", "ExecutionAuditRegistry", "execution_audit"]