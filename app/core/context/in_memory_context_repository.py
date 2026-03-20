"""
In-Memory Context Repository Implementation.

Layer 6 abstraction + Layer 9 identity boundary.

🔒 ISOLATION:
- Dict keyed by UserIdentity (not str)
- Each (tenant, user) pair is isolated
- Zero cross-tenant contamination

🔒 SCHEMA CONSISTENCY:
- All context creation methods use identical schema
- Schema order is consistent everywhere
- No field omission in any path
"""

import time

from typing import Optional, Dict, Any
from typing import Optional
from app.core.context.context_repository import ContextRepository
from app.core.identity.user_identity import UserIdentity


class InMemoryContextRepository(ContextRepository):
    """
    Manages conversation state + slot memory for each user identity.
    Simple in-memory storage.
    
    🔒 LAYER 3 CONSTRAINTS:
    - Domain slot is immutable after INIT
    - Domain-specific slots can be added at runtime
    - No direct slot mutation allowed outside update_slot()
    
    🔒 LAYER 9 CONSTRAINT:
    - Storage keyed by UserIdentity (multi-tenant isolation)
    
    🔒 SCHEMA CONSISTENCY:
    All context instances have identical shape:
    {
        "user_id": str,
        "tenant_id": str,
        "state": str,
        "phase": str | None,
        "slots": dict | None,
        "execution_status": Any | None,
        "execution_result": Any | None,
        "execution_mode": str,
        "data": dict
    }
    """
    
    # Context schema (canonical structure)
    _DEFAULT_CONTEXT = {
        "user_id": None,  # Will be set per identity
        "tenant_id": None,  # Will be set per identity
        "conversation_state": {
            "state": "IDLE",
            "phase": None,
        },
        "slots": None,
        "execution_status": None,
        "execution_result": None,
        "execution_mode": "SINGLE_DOMAIN",
        "execution_state": {
            "execution_id": None,
            "started_at": None,
            "lifecycle_status": None,
            "attempt": 0,
        },
        "data": {},
        "meta": {}
    }
    
    def __init__(self):
        """
        Initialize context manager.
        
        🔥 CRITICAL: Must be __init__ not init
        """
        # Dictionary to store user contexts
        # Key: UserIdentity, Value: {state, phase, slots, data, ...}
        self.contexts: Dict[UserIdentity, Dict] = {}
    
    def _create_context(self, identity: UserIdentity) -> Dict:
        """
        Create a new context with consistent schema.
        
        🔒 SCHEMA CONSISTENCY:
        All new contexts use identical structure.
        
        Args:
            identity: UserIdentity
            
        Returns:
            Context dict with all required fields
        """
        return {
            "user_id": identity.user_id,
            "tenant_id": identity.tenant_id,
            "conversation_state": {
                "state": "IDLE",
                "phase": None,
            },
            "slots": None,
            "execution_status": None,
            "execution_result": None,
            "execution_mode": "SINGLE_DOMAIN",
            "execution_state": {
                "execution_id": None,
                "started_at": None,
                "lifecycle_status": None,
                "attempt": 0,
            },
            "data": {},
            "meta": {}
        }
    
    def get_context(self, identity: UserIdentity):
        """Get context for a user identity. Create if doesn't exist."""
        if identity not in self.contexts:
            self.contexts[identity] = self._create_context(identity)
        context = self.contexts[identity]
        self._validate_context_shape(context)
        self._validate_serializable(context)
        return context
    
    def update_state(self, identity: UserIdentity, state, phase=None):
        """Update user state and phase."""
        context = self.get_context(identity)
        conversation_state = context.setdefault("conversation_state", {})
        conversation_state["state"] = state
        conversation_state["phase"] = phase
        return context
    
    def initialize_slots(self, identity: UserIdentity):
        """
        Initialize empty slot container.
        
        Includes base slots + domain placeholder.
        """
        context = self.get_context(identity)
        context["slots"] = {
            "domain": None,
            "task_type": None,
            "items": [],
            "delivery_type": None
        }
        return context["slots"]
    
    def update_slot(self, identity: UserIdentity, slot_key, slot_value):
        """
        Update a specific slot.
        
        🔒 LAYER 3 RULES:
        - Domain slot: can only be set once (immutable)
        - Items: must be dict with name + quantity
        - Task_type, delivery_type: standard
        - Other slots: generic support for domain-specific slots (runtime extension)
        
        Args:
            identity: UserIdentity
            slot_key: Slot key to update
            slot_value: Value to set
        """
        context = self.get_context(identity)
        
        # Ensure slots exist
        if context["slots"] is None:
            self.initialize_slots(identity)
        
        slots = context["slots"]
        
        # 🔒 SPECIAL HANDLING: Domain slot (immutable)
        if slot_key == "domain":
            # Domain can only be set once (during INIT)
            if slots.get("domain") is not None:
                raise ValueError(f"Domain already set to '{slots['domain']}'. Cannot change domain after INIT.")
            slots["domain"] = slot_value
            return slots
        
        # Items: structured handling
        if slot_key == "items":
            # Assert proper structure
            assert isinstance(slot_value, dict), "Item must be dict"
            assert isinstance(slot_value.get("name"), str), "Item name must be string"
            
            # Find existing item with same name
            existing = next(
                (item for item in slots["items"] if item["name"] == slot_value["name"]),
                None
            )
            
            if existing:
                # Update existing item's quantity if provided
                if slot_value.get("quantity") is not None:
                    existing["quantity"] = slot_value["quantity"]
            else:
                # Append new item (clean structure)
                slots["items"].append({
                    "name": slot_value["name"],
                    "quantity": slot_value.get("quantity")
                })
        
        # Task type
        elif slot_key == "task_type":
            slots["task_type"] = slot_value
        
        # Delivery type
        elif slot_key == "delivery_type":
            slots["delivery_type"] = slot_value
        
        # 🆕 GENERIC SLOT SUPPORT: Domain-specific slots (runtime extension)
        else:
            # Allow any other slot key (for domain-specific extensions like "size")
            slots[slot_key] = slot_value
        
        return slots
    
    def update_quantity_last_item(self, identity: UserIdentity, quantity):
        """
        DEPRECATED: No longer used.
        
        Kept for backward compatibility but should not be called.
        Items now include quantity in the entity dict directly.
        """
        raise NotImplementedError(
            "update_quantity_last_item() is deprecated. "
            "Items must include quantity in entity dict: {'name': 'pizza', 'quantity': 2}"
        )
    
    def get_slots(self, identity: UserIdentity):
        """Get current slot state."""
        context = self.get_context(identity)
        return context["slots"]
    
    def replace_slots(self, identity: UserIdentity, slots: dict) -> dict:
        """
        Replace entire slot state atomically.
        
        Called by orchestrator after domain.merge_slots() returns
        full updated slot dict. Domain is sole authority over slot shape.
        """
        context = self.get_context(identity)
        context["slots"] = slots
        return slots
    
    def clear_slots(self, identity: UserIdentity) -> None:
        """Clear all slots (used when cancelling or completing)."""
        context = self.get_context(identity)
        context["slots"] = None
        return context
    
    def clear_context(self, identity: UserIdentity):
        """
        Clear entire user context (reset to IDLE).
        
        🔒 SCHEMA CONSISTENCY:
        Matches _create_context() schema exactly.
        All fields initialized to starting state.
        """
        if identity in self.contexts:
            self.contexts[identity] = {
                "user_id": identity.user_id,
                "tenant_id": identity.tenant_id,
                "conversation_state": {
                    "state": "IDLE",
                    "phase": None,
                },
                "slots": None,
                "execution_status": None,
                "execution_result": None,
                "execution_mode": "SINGLE_DOMAIN",
                "execution_state": {
                    "execution_id": None,
                    "started_at": None,
                    "lifecycle_status": None,
                    "attempt": 0,
                },
                "data": {},
                "meta": {}
            }
    
    def set_execution_status(self, identity: UserIdentity, status) -> None:
        """
        Set execution status.
        
        🔒 RULE: Only allowed during EXECUTING state
        
        Args:
            identity: UserIdentity
            status: ExecutionStatus enum value
            
        Raises:
            ValueError if state is not EXECUTING
        """
        context = self.get_context(identity)
        
        # 🔒 GUARD: execution_status only during EXECUTING
        if self.get_state(identity) != "EXECUTING":
            raise ValueError(
                f"execution_status can only be set during EXECUTING state, "
                f"current state: {self.get_state(identity)}"
            )
        
        context["execution_status"] = status.value if hasattr(status, "value") else status
        return context
    
    def set_execution_result(self, identity: UserIdentity, result) -> None:
        """
        Store execution result for later retrieval.
        
        Args:
            identity: UserIdentity
            result: ExecutionResult object
        """
        context = self.get_context(identity)
        context["execution_result"] = result.to_dict() if hasattr(result, "to_dict") else result
    
    def clear_execution_context(self, identity: UserIdentity, reset_attempt: bool = False):
        context = self.get_context(identity)
        context["execution_status"] = None
        context["execution_result"] = None
        context["execution_started_at"] = None
        current_execution_id = self.get_execution_id(identity)
        if current_execution_id:
            context["last_execution_id"] = current_execution_id
        context["execution_id"] = None
        execution_state = context.get("execution_state")
        if execution_state:
            execution_state["execution_id"] = None
            execution_state["started_at"] = None
            execution_state["lifecycle_status"] = None
            if reset_attempt:
                execution_state["attempt"] = 0
        return context
    
    def set_execution_mode(self, identity: UserIdentity, mode):
        """
        Set execution mode (SINGLE_DOMAIN or MULTI_DOMAIN).
        
        🔒 LAYER 5 RULE:
        - Stored in context, not slots
        - Set at confirmation time
        - Used for routing decisions
        
        Args:
            identity: UserIdentity
            mode: "SINGLE_DOMAIN" or "MULTI_DOMAIN"
        """
        context = self.get_context(identity)
        if context:
            context["execution_mode"] = mode
    
    def get_execution_mode(self, identity: UserIdentity):
        """
        Get execution mode for user identity.
        
        Args:
            identity: UserIdentity
            
        Returns:
            "SINGLE_DOMAIN" (default) or "MULTI_DOMAIN"
        """
        context = self.get_context(identity)
        if context:
            return context.get("execution_mode", "SINGLE_DOMAIN")
        return "SINGLE_DOMAIN"
    
    def get_last_execution_id(self, identity: UserIdentity) -> Optional[str]:
        """Get last completed execution ID."""
        context = self.get_context(identity)
        return context.get("last_execution_id")
    
    def get_state(self, identity: UserIdentity) -> str:
        context = self.get_context(identity)
        return context["conversation_state"]["state"]

    def get_phase(self, identity: UserIdentity) -> Optional[str]:
        context = self.get_context(identity)
        return context["conversation_state"]["phase"]

    def get_active_domain(self, identity: UserIdentity) -> Optional[str]:
        slots = self.get_slots(identity)
        return slots.get("domain") if slots else None

    def get_execution_id(self, identity: UserIdentity) -> Optional[str]:
        context = self.get_context(identity)
        execution_state = context.get("execution_state")
        if execution_state:
            return execution_state.get("execution_id")
        return None

    def get_execution_started_at(self, identity: UserIdentity) -> Optional[float]:
        context = self.get_context(identity)
        execution_state = context.get("execution_state")
        if execution_state:
            return execution_state.get("started_at")
        return None
    
    def set_execution_id(self, identity: UserIdentity, execution_id: str) -> None:
        context = self.get_context(identity)
        execution_state = context.setdefault("execution_state", {})
        execution_state["execution_id"] = execution_id

    def set_execution_started_at(self, identity: UserIdentity, timestamp: float) -> None:
        context = self.get_context(identity)
        execution_state = context.setdefault("execution_state", {})
        execution_state["started_at"] = timestamp
    
    def get_lifecycle_status(self, identity: UserIdentity):
        from app.core.execution.execution_models import ExecutionLifecycleStatus
        context = self.get_context(identity)
        execution_state = context.get("execution_state")
        if execution_state:
            value = execution_state.get("lifecycle_status")
            if value is not None:
                return ExecutionLifecycleStatus(value)
        return None

    def set_lifecycle_status(self, identity: UserIdentity, status) -> None:
        from app.core.execution.execution_models import (
            ExecutionLifecycleStatus,
            is_valid_execution_lifecycle_transition
        )
        context = self.get_context(identity)
        execution_state = context.setdefault("execution_state", {})
        current_value = execution_state.get("lifecycle_status")
        current = ExecutionLifecycleStatus(current_value) if current_value is not None else None

        # Allow setting INITIATED from None (fresh execution)
        if current is None:
            if status != ExecutionLifecycleStatus.INITIATED:
                raise ValueError(
                    f"First lifecycle status must be INITIATED, got {status}"
                )
        else:
            if not is_valid_execution_lifecycle_transition(current, status):
                raise ValueError(
                    f"Invalid lifecycle transition: {current} → {status}"
                )
        
        execution_state["lifecycle_status"] = status.value
        if status == ExecutionLifecycleStatus.INITIATED:
            current_attempt = execution_state.get("attempt", 0)
            execution_state["attempt"] = current_attempt + 1

    def get_attempt(self, identity: UserIdentity) -> int:
        context = self.get_context(identity)
        execution_state = context.get("execution_state")
        if execution_state:
            return execution_state.get("attempt", 0)
        return 0    
    
    def set_meta(self, identity: UserIdentity, key: str, value) -> None:
        """Store metadata value. Separate from slots. No effect on state machine."""
        context = self.get_context(identity)
        if "meta" not in context:
            context["meta"] = {}
        context["meta"][key] = value

    def get_meta(self, identity: UserIdentity, key: str, default=None):
        """Retrieve metadata value by key. Returns default if not found."""
        context = self.get_context(identity)
        return context.get("meta", {}).get(key, default)
    
    def _validate_context_shape(self, context: dict) -> None:
        """Enforce context shape invariants. Fail fast on structural drift."""
        assert "conversation_state" in context, \
            "Context missing 'conversation_state'"
        assert isinstance(context["conversation_state"], dict), \
            "conversation_state must be dict"
        assert "state" in context["conversation_state"], \
            "conversation_state missing 'state'"
        assert "phase" in context["conversation_state"], \
            "conversation_state missing 'phase'"

        assert "execution_state" in context, \
            "Context missing 'execution_state'"
        assert isinstance(context["execution_state"], dict), \
            "execution_state must be dict"
        assert "execution_id" in context["execution_state"], \
            "execution_state missing 'execution_id'"
        assert "started_at" in context["execution_state"], \
            "execution_state missing 'started_at'"
        assert "lifecycle_status" in context["execution_state"], \
            "execution_state missing 'lifecycle_status'"
        assert "attempt" in context["execution_state"], \
            "execution_state missing 'attempt'"
        
    def _validate_serializable(self, context: dict) -> None:
        """Enforce JSON-serializable shape. Fail fast on non-serializable types."""
        import json
        try:
            json.dumps(context)
        except (TypeError, ValueError) as e:
            raise ValueError(f"Context is not JSON-serializable: {e}")    
        
    def reset(self) -> None:
        """Clear all contexts for test isolation."""
        self.contexts.clear()  

    def get_stale_executions(self, timeout_seconds: int) -> list:
        """Return identities with stale INITIATED executions."""
        now = time.time()
        stale = []
        for identity, context in self.contexts.items():
            execution_state = context.get("execution_state", {})
            if (execution_state.get("lifecycle_status") == "INITIATED"
                    and execution_state.get("started_at") is not None
                    and now - execution_state["started_at"] > timeout_seconds):
                stale.append(identity)
        return stale

    def get_audit_log(self, identity: UserIdentity, limit: int = 50) -> list:
        """Audit is a persistence concern — InMemory returns empty list."""
        return []


# Create single instance to use everywhere
