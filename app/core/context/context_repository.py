from abc import ABC, abstractmethod
from typing import Dict, Optional, Any

from app.core.identity.user_identity import UserIdentity


class ContextRepository(ABC):
    """
    app/core/context/context_repository.py
    Abstract interface for context storage.
    
    Layer 6 abstraction + Layer 9 identity boundary.
    
    Defines contract for managing conversation state + slot memory per user identity.
    No implementation. Signature only.
    
    🔒 IDENTITY RULE:
    - All methods accept UserIdentity (not str user_id)
    - Storage is keyed by identity
    - Enforces multi-tenant isolation

    🔒 ATOMICITY RULE:
    - All operations are assumed atomic per identity
    - No cross-identity interference guaranteed
    - Persistent implementations must enforce atomic read-modify-write
    - get_context() returns a snapshot — callers must not mutate returned dict

    🔒 PERSISTENCE RULE:
    - Storage key encoding is the responsibility of the implementation
    - UserIdentity must be converted to a string key (e.g. '{tenant_id}:{user_id}')
    - Identity object must never be used as a raw storage key in persistent backends
    """
    
    @abstractmethod
    def get_context(self, identity: UserIdentity) -> Dict[str, Any]:
        """Get context for a user identity. Create if doesn't exist."""
        pass
    
    @abstractmethod
    def update_state(self, identity: UserIdentity, state: str, phase: Optional[str] = None) -> Dict[str, Any]:
        """Update user state and phase."""
        pass
    
    @abstractmethod
    def initialize_slots(self, identity: UserIdentity) -> Dict[str, Any]:
        """Initialize empty slot container."""
        pass
    
    @abstractmethod
    def update_slot(self, identity: UserIdentity, slot_key: str, slot_value: Any) -> Dict[str, Any]:
        """Update a specific slot."""
        pass
    
    @abstractmethod
    def get_slots(self, identity: UserIdentity) -> Optional[Dict[str, Any]]:
        """Get current slot state."""
        pass

    @abstractmethod
    def replace_slots(self, identity: UserIdentity, slots: dict) -> dict:
        """Replace entire slot state atomically."""
        pass
    
    @abstractmethod
    def clear_slots(self, identity: UserIdentity) -> None:
        """Clear all slots."""
        pass
    
    @abstractmethod
    def clear_context(self, identity: UserIdentity) -> None:
        """Clear entire user context (reset to IDLE)."""
        pass
    
    @abstractmethod
    def set_execution_status(self, identity: UserIdentity, status: Any) -> None:
        """Set execution status."""
        pass
    
    @abstractmethod
    def set_execution_result(self, identity: UserIdentity, result: Any) -> None:
        """Store execution result."""
        pass
    
    @abstractmethod
    def clear_execution_context(self, identity: UserIdentity, reset_attempt: bool = False) -> None:
        """Clear execution status and result."""
        pass
    
    @abstractmethod
    def set_execution_mode(self, identity: UserIdentity, mode: str) -> None:
        """Set execution mode (SINGLE_DOMAIN or MULTI_DOMAIN)."""
        pass
    
    @abstractmethod
    def get_execution_mode(self, identity: UserIdentity) -> str:
        """Get execution mode for user."""
        pass

    @abstractmethod
    def get_last_execution_id(self, identity: UserIdentity) -> Optional[str]:
        """Get last completed execution ID."""
        pass

    @abstractmethod
    def get_state(self, identity: UserIdentity) -> str:
        """Get current conversation state."""
        pass

    @abstractmethod
    def get_phase(self, identity: UserIdentity) -> Optional[str]:
        """Get current conversation phase."""
        pass

    @abstractmethod
    def get_active_domain(self, identity: UserIdentity) -> Optional[str]:
        """Get active domain from slots."""
        pass

    @abstractmethod
    def get_execution_id(self, identity: UserIdentity) -> Optional[str]:
        """Get current execution ID."""
        pass

    @abstractmethod
    def get_execution_started_at(self, identity: UserIdentity) -> Optional[float]:
        """Get execution start timestamp."""
        pass

    @abstractmethod
    def set_execution_id(self, identity: UserIdentity, execution_id: str) -> None:
        """Set current execution ID."""
        pass

    @abstractmethod
    def set_execution_started_at(self, identity: UserIdentity, timestamp: float) -> None:
        """Set execution start timestamp."""
        pass

    @abstractmethod
    def get_lifecycle_status(self, identity: UserIdentity) -> Optional[Any]:
        """Get current execution lifecycle status."""
        pass

    @abstractmethod
    def set_lifecycle_status(self, identity: UserIdentity, status: Any) -> None:
        """Set execution lifecycle status through transition validator."""
        pass

    @abstractmethod
    def get_attempt(self, identity: UserIdentity) -> int:
        """Get current execution attempt count."""
        pass

    @abstractmethod
    def set_meta(self, identity: UserIdentity, key: str, value) -> None:
        """Store metadata value separately from slots."""
        raise NotImplementedError

    @abstractmethod
    def get_meta(self, identity: UserIdentity, key: str, default=None):
        """Retrieve metadata value by key."""
        raise NotImplementedError

    @abstractmethod
    def reset(self) -> None:
        """Reset all stored contexts. Used for test isolation."""
        pass

    @abstractmethod
    def get_stale_executions(self, timeout_seconds: int) -> list:
        """
        Return list of UserIdentity with stale INITIATED executions.
        Stale = lifecycle_status == INITIATED and started_at != None
        and now - started_at > timeout_seconds.
        Pure query — no mutation.
        """
        pass

    @abstractmethod
    def get_audit_log(self, identity: UserIdentity, limit: int = 50) -> list:
        """
        Return lifecycle audit entries for identity, newest first.
        Returns empty list for implementations that do not persist audit.
        """
        pass