"""
SQLite-backed Context Repository.

Phase 13C — SQLAlchemy migration.

🔒 DESIGN — Option B: load → inject → super → save
    Every mutating override:
        1. _inject(identity)     — load from DB → self.contexts[identity]
                                   returns (context, injected: bool)
                                   if already injected (nested call), returns
                                   existing reference and injected=False
        2. super().method()      — parent operates on self.contexts[identity]
        3. _extract_and_save()   — only if injected=True (outermost call)
                                   pops self.contexts[identity] → persist DB

    Nested mutator safety:
        If parent mutator internally calls another mutator, the inner _inject
        finds identity already in self.contexts and returns injected=False.
        Inner finally does NOT pop or save. Outer finally owns the single save.

🔒 THREAD SAFETY:
    Orchestrator per-user locking prevents concurrent mutation of same identity.
    SQLAlchemy engine handles connection pooling and thread safety.
    self.contexts used only as transient injection surface — never accumulates.

🔒 INHERITED (unchanged):
    _create_context, _validate_context_shape, _validate_serializable
    All pure getters (get_state, get_phase, get_slots, etc.)
    All business logic — slot merging, domain locking, lifecycle guards

🔒 KNOWN DEBT:
    INSERT OR REPLACE is SQLite syntax.
    TODO Phase 13G: Replace with INSERT ... ON CONFLICT for Postgres.
"""

import json
import time
from app.events.event_emitter import emit
from typing import Any, Dict, Optional, Tuple

from sqlalchemy import text

from app.core.context.in_memory_context_repository import InMemoryContextRepository
from app.core.identity.user_identity import UserIdentity
from app.db.engine import get_engine


class SQLiteContextRepository(InMemoryContextRepository):
    """
    SQLAlchemy-backed persistent context repository.

    Storage adapter over InMemoryContextRepository.
    Uses self.contexts as transient injection surface for parent mutations.
    All persistence goes through SQLAlchemy engine.
    self.contexts never accumulates state.
    """

    def __init__(self, db_path: str = None):
        super().__init__()  # initializes self.contexts = {}
        # db_path ignored — engine controls DB path via DATABASE_URL
        # Accepted for backward compatibility with existing test instantiation
        self._pending_audit = {}

    def _identity_to_key(self, identity: UserIdentity) -> str:
        """Encode UserIdentity as deterministic string storage key."""
        assert identity.tenant_id and isinstance(identity.tenant_id, str), \
            "identity.tenant_id must be non-empty string"
        assert identity.user_id and isinstance(identity.user_id, str), \
            "identity.user_id must be non-empty string"
        return f"{identity.tenant_id}:{identity.user_id}"

    # ===== STORAGE PRIMITIVES =====

    def _save_context(self, identity: UserIdentity, context: dict, audit_entries: list = None) -> None:
        """Validate and persist full context snapshot atomically."""
        self._validate_context_shape(context)
        self._validate_serializable(context)
        payload = json.dumps(context)
        key = self._identity_to_key(identity)
        # TODO Phase 13G: Replace INSERT OR REPLACE with INSERT ... ON CONFLICT for Postgres
        with get_engine().begin() as conn:
            conn.execute(text(
                "INSERT OR REPLACE INTO contexts "
                "(storage_key, context_json, updated_at) VALUES (:key, :payload, :now)"
            ), {"key": key, "payload": payload, "now": time.time()})
            for entry in (audit_entries or []):
                conn.execute(text(
                    "INSERT INTO execution_audit "
                    "(tenant_id, user_id, storage_key, execution_id, "
                    "event_type, from_value, to_value, timestamp) "
                    "VALUES (:tenant_id, :user_id, :storage_key, :execution_id, "
                    ":event_type, :from_value, :to_value, :timestamp)"
                ), entry)

    def _load_context(self, identity: UserIdentity) -> Optional[dict]:
        """Load and deserialize context snapshot. Returns None if not found."""
        key = self._identity_to_key(identity)
        with get_engine().connect() as conn:
            row = conn.execute(
                text("SELECT context_json FROM contexts WHERE storage_key = :key"),
                {"key": key}
            ).fetchone()
        return json.loads(row[0]) if row else None

    def _inject(self, identity: UserIdentity) -> Tuple[dict, bool]:
        """
        Load from DB and inject into self.contexts.

        Returns (context, injected: bool).

        If identity already in self.contexts (nested mutator call),
        returns existing live reference and injected=False.
        Caller must NOT call _extract_and_save if injected=False.

        If identity not in self.contexts, loads from DB (or creates fresh),
        injects, and returns injected=True.
        Caller MUST call _extract_and_save in finally if injected=True.
        """
        if identity in self.contexts:
            return self.contexts[identity], False
        context = self._load_context(identity)
        if context is None:
            context = self._create_context(identity)
        self.contexts[identity] = context
        return context, True

    def _extract_and_save(self, identity: UserIdentity) -> None:
        context = self.contexts.pop(identity, None)
        audit_entries = self._pending_audit.pop(identity, [])
        if context is not None:
            self._save_context(identity, context, audit_entries)

    # ===== CONTEXT LIFECYCLE =====

    def get_context(self, identity: UserIdentity) -> Dict[str, Any]:
        """
        Return context for identity.
        If injected (inside mutation scope), return live reference.
        Otherwise load from DB, validate, return snapshot.
        """
        if identity in self.contexts:
            return self.contexts[identity]
        context = self._load_context(identity)
        if context is None:
            context = self._create_context(identity)
            self._save_context(identity, context)
        self._validate_context_shape(context)
        self._validate_serializable(context)
        return context

    def clear_context(self, identity: UserIdentity) -> None:
        """Reset context to fresh schema in DB."""
        context = self._create_context(identity)
        self._save_context(identity, context)
        self.contexts.pop(identity, None)

    def reset(self) -> None:
        with get_engine().begin() as conn:
            conn.execute(text("DELETE FROM contexts"))
            conn.execute(text("DELETE FROM execution_audit"))
        self.contexts.clear()
        self._pending_audit.clear()

    # ===== MUTATING OVERRIDES =====
    #
    # Pattern:
    #   _, injected = self._inject(identity)
    #   try:
    #       return super().method(...)
    #   finally:
    #       if injected:
    #           self._extract_and_save(identity)
    #
    # injected=False means nested call — outer owns save, inner does nothing.
    # try/finally guarantees cleanup even if super() raises.

    def initialize_slots(self, identity: UserIdentity) -> Dict[str, Any]:
        _, injected = self._inject(identity)
        try:
            return super().initialize_slots(identity)
        finally:
            if injected:
                self._extract_and_save(identity)

    def update_slot(self, identity: UserIdentity, slot_key: str, slot_value: Any) -> Dict[str, Any]:
        import json as _json
        _, injected = self._inject(identity)
        from_slots = self.contexts[identity].get("slots")
        from_value = _json.dumps(from_slots, sort_keys=True) if from_slots is not None else None
        try:
            result = super().update_slot(identity, slot_key, slot_value)
            to_slots = self.contexts[identity].get("slots")
            to_value = _json.dumps(to_slots, sort_keys=True) if to_slots is not None else None
            if to_value != from_value:
                self._pending_audit.setdefault(identity, []).append({
                    "tenant_id": identity.tenant_id,
                    "user_id": identity.user_id,
                    "storage_key": self._identity_to_key(identity),
                    "execution_id": self.contexts[identity].get("execution_state", {}).get("execution_id"),
                    "event_type": "SLOT_MUTATION",
                    "from_value": from_value,
                    "to_value": to_value,
                    "timestamp": time.time(),
                })
                emit(
                    tenant_id=identity.tenant_id,
                    user_id=identity.user_id,
                    event_type="SLOT_MUTATION",
                    payload={
                        "from_slots": from_slots,
                        "to_slots": to_slots,
                    },
                )
            if injected:
                self._extract_and_save(identity)
            return result
        except Exception:
            if injected:
                self.contexts.pop(identity, None)
                self._pending_audit.pop(identity, None)
            raise

    def replace_slots(self, identity: UserIdentity, slots: dict) -> dict:
        import json as _json
        _, injected = self._inject(identity)
        from_slots = self.contexts[identity].get("slots")
        from_value = _json.dumps(from_slots, sort_keys=True) if from_slots is not None else None
        try:
            result = super().replace_slots(identity, slots)
            to_slots = self.contexts[identity].get("slots")
            to_value = _json.dumps(to_slots, sort_keys=True) if to_slots is not None else None
            if to_value != from_value:
                self._pending_audit.setdefault(identity, []).append({
                    "tenant_id": identity.tenant_id,
                    "user_id": identity.user_id,
                    "storage_key": self._identity_to_key(identity),
                    "execution_id": self.contexts[identity].get("execution_state", {}).get("execution_id"),
                    "event_type": "SLOT_MUTATION",
                    "from_value": from_value,
                    "to_value": to_value,
                    "timestamp": time.time(),
                })
                emit(
                    tenant_id=identity.tenant_id,
                    user_id=identity.user_id,
                    event_type="SLOT_MUTATION",
                    payload={
                        "from_slots": from_slots,
                        "to_slots": to_slots,
                    },
                )
            if injected:
                self._extract_and_save(identity)
            return result
        except Exception:
            if injected:
                self.contexts.pop(identity, None)
                self._pending_audit.pop(identity, None)
            raise

    def clear_slots(self, identity: UserIdentity) -> None:
        _, injected = self._inject(identity)
        try:
            super().clear_slots(identity)
        finally:
            if injected:
                self._extract_and_save(identity)

    def set_execution_status(self, identity: UserIdentity, status: Any) -> None:
        _, injected = self._inject(identity)
        try:
            super().set_execution_status(identity, status)
        finally:
            if injected:
                self._extract_and_save(identity)

    def set_execution_result(self, identity: UserIdentity, result: Any) -> None:
        _, injected = self._inject(identity)
        try:
            super().set_execution_result(identity, result)
        finally:
            if injected:
                self._extract_and_save(identity)

    def set_execution_mode(self, identity: UserIdentity, mode: str) -> None:
        _, injected = self._inject(identity)
        try:
            super().set_execution_mode(identity, mode)
        finally:
            if injected:
                self._extract_and_save(identity)

    def clear_execution_context(self, identity: UserIdentity, reset_attempt: bool = False) -> None:
        _, injected = self._inject(identity)
        try:
            super().clear_execution_context(identity, reset_attempt)
        finally:
            if injected:
                self._extract_and_save(identity)

    def set_execution_id(self, identity: UserIdentity, execution_id: str) -> None:
        _, injected = self._inject(identity)
        try:
            super().set_execution_id(identity, execution_id)
        finally:
            if injected:
                self._extract_and_save(identity)

    def set_execution_started_at(self, identity: UserIdentity, timestamp: float) -> None:
        _, injected = self._inject(identity)
        try:
            super().set_execution_started_at(identity, timestamp)
        finally:
            if injected:
                self._extract_and_save(identity)

    def set_meta(self, identity: UserIdentity, key: str, value) -> None:
        _, injected = self._inject(identity)
        try:
            super().set_meta(identity, key, value)
        finally:
            if injected:
                self._extract_and_save(identity)            

    def set_lifecycle_status(self, identity: UserIdentity, status: Any) -> None:
        _, injected = self._inject(identity)
        from_value = self.contexts[identity]["execution_state"]["lifecycle_status"]
        try:
            super().set_lifecycle_status(identity, status)
            to_value = self.contexts[identity]["execution_state"]["lifecycle_status"]
            if to_value != from_value:
                self._pending_audit.setdefault(identity, []).append({
                    "tenant_id": identity.tenant_id,
                    "user_id": identity.user_id,
                    "storage_key": self._identity_to_key(identity),
                    "execution_id": self.contexts[identity]["execution_state"].get("execution_id"),
                    "event_type": "LIFECYCLE_TRANSITION",
                    "from_value": from_value,
                    "to_value": to_value,
                    "timestamp": time.time(),
                })
            if injected:
                self._extract_and_save(identity)
        except Exception:
            if injected:
                self.contexts.pop(identity, None)
                self._pending_audit.pop(identity, None)
            raise

    def update_state(self, identity: UserIdentity, state: str, phase=None) -> dict:
        import json as _json
        _, injected = self._inject(identity)
        old_state = self.contexts[identity]["conversation_state"]["state"]
        old_phase = self.contexts[identity]["conversation_state"]["phase"]
        try:
            result = super().update_state(identity, state, phase)
            new_state = self.contexts[identity]["conversation_state"]["state"]
            new_phase = self.contexts[identity]["conversation_state"]["phase"]
            if new_state != old_state or new_phase != old_phase:
                self._pending_audit.setdefault(identity, []).append({
                    "tenant_id": identity.tenant_id,
                    "user_id": identity.user_id,
                    "storage_key": self._identity_to_key(identity),
                    "execution_id": self.contexts[identity].get("execution_state", {}).get("execution_id"),
                    "event_type": "STATE_TRANSITION",
                    "from_value": _json.dumps({"state": old_state, "phase": old_phase}),
                    "to_value": _json.dumps({"state": new_state, "phase": new_phase}),
                    "timestamp": time.time(),
                })
                emit(
                    tenant_id=identity.tenant_id,
                    user_id=identity.user_id,
                    event_type="STATE_TRANSITION",
                    payload={
                        "from_state": old_state,
                        "from_phase": old_phase,
                        "to_state": new_state,
                        "to_phase": new_phase,
                    },
                )
            if injected:
                self._extract_and_save(identity)
            return result
        except Exception:
            if injected:
                self.contexts.pop(identity, None)
                self._pending_audit.pop(identity, None)
            raise

    def get_stale_executions(self, timeout_seconds: int) -> list:
        """Return identities with stale INITIATED executions."""
        now = time.time()
        with get_engine().connect() as conn:
            rows = conn.execute(
                text("SELECT storage_key, context_json FROM contexts")
            ).fetchall()
        stale = []
        for storage_key, context_json in rows:
            context = json.loads(context_json)
            execution_state = context.get("execution_state", {})
            if (execution_state.get("lifecycle_status") == "INITIATED"
                    and execution_state.get("started_at") is not None
                    and now - execution_state["started_at"] > timeout_seconds):
                tenant_id, user_id = storage_key.split(":", 1)
                stale.append(UserIdentity(tenant_id=tenant_id, user_id=user_id))
        return stale

    def get_audit_log(self, identity: UserIdentity, limit: int = 50) -> list:
        """Return lifecycle audit entries for identity, newest first."""
        key = self._identity_to_key(identity)
        with get_engine().connect() as conn:
            rows = conn.execute(
                text(
                    "SELECT event_type, from_value, to_value, execution_id, timestamp "
                    "FROM execution_audit "
                    "WHERE storage_key = :key "
                    "ORDER BY timestamp DESC LIMIT :limit"
                ),
                {"key": key, "limit": limit}
            ).fetchall()
        return [
            {
                "event_type": row[0],
                "from_value": row[1],
                "to_value": row[2],
                "execution_id": row[3],
                "timestamp": row[4],
            }
            for row in rows
        ]