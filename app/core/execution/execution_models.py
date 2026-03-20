from enum import Enum
from dataclasses import dataclass
from typing import Optional, Dict, Any


class ExecutionStatus(Enum):
    """
    Execution-level status (separate from state machine).
    
    Only active during EXECUTING state.
    Cleared when transitioning to IDLE.
    """
    PENDING = "pending"              # Just entered EXECUTING
    CHECKING = "checking"            # Pre-execution validation
    APPROVED = "approved"            # Ready to execute
    REJECTED = "rejected"            # Pre-execution check failed
    FAILED = "failed"                # Execution failed
    COMPLETED = "completed"          # Successfully executed

class ExecutionLifecycleStatus(Enum):
    """
    Business lifecycle authority for execution attempts.
    
    Separate from ExecutionStatus (pipeline enum).
    
    🔒 RULES:
    - INITIATED is the only non-terminal state
    - All others are terminal — no further transitions
    - Transitions enforced via is_valid_execution_lifecycle_transition()
    - Never inferred from ExecutionStatus
    - Never directly mutated — always through repository
    """
    INITIATED = "INITIATED"
    SUCCESS   = "SUCCESS"
    FAILED    = "FAILED"
    TIMEOUT   = "TIMEOUT"
    ABORTED   = "ABORTED"
    REJECTED  = "REJECTED"


EXECUTION_LIFECYCLE_TRANSITIONS = {
    ExecutionLifecycleStatus.INITIATED: {
        ExecutionLifecycleStatus.SUCCESS,
        ExecutionLifecycleStatus.FAILED,
        ExecutionLifecycleStatus.TIMEOUT,
        ExecutionLifecycleStatus.ABORTED,
        ExecutionLifecycleStatus.REJECTED
    },
    ExecutionLifecycleStatus.SUCCESS:  set(),
    ExecutionLifecycleStatus.FAILED:   set(),
    ExecutionLifecycleStatus.TIMEOUT:  set(),
    ExecutionLifecycleStatus.ABORTED:  set(),
    ExecutionLifecycleStatus.REJECTED: set()
}


def is_valid_execution_lifecycle_transition(
    current: ExecutionLifecycleStatus,
    next_status: ExecutionLifecycleStatus
) -> bool:
    """Validate execution lifecycle transition."""
    return next_status in EXECUTION_LIFECYCLE_TRANSITIONS.get(current, set())   


class FailureCode(Enum):
    """
    Structured failure reason codes.
    
    🔒 Must be enum, not raw strings.
    """
    OUT_OF_STOCK = "out_of_stock"
    DELIVERY_UNAVAILABLE = "delivery_unavailable"
    SHOP_CLOSED = "shop_closed"
    AREA_BLOCKED = "area_blocked"
    SYSTEM_ERROR = "system_error"
    TIMEOUT = "timeout"
    INVALID_PAYLOAD = "invalid_payload"
    UNKNOWN = "unknown"


from typing import Optional, Dict, Any

@dataclass
class FailureReason:
    """
    Failure reason with optional metadata.
    
    🆕 LAYER 5: metadata field for hybrid execution results
    
    🔒 BACKWARD COMPATIBLE:
    - metadata is optional
    - Existing code works unchanged
    - to_dict() only includes if present
    """
    code: FailureCode
    message: str
    retry_possible: bool
    metadata: Optional[Dict[str, Any]] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dict (backward compatible)."""
        data = {
            "code": self.code.value,
            "message": self.message,
            "retry_possible": self.retry_possible
        }
        
        # Only include metadata if present
        if self.metadata is not None:
            data["metadata"] = self.metadata
        
        return data
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dict for response."""
        return {
            "code": self.code.value,
            "message": self.message,
            "retry_possible": self.retry_possible,
            "metadata": self.metadata
        }


@dataclass
class ExecutionResult:
    """
    Result from execution handler.
    
    🔒 LAYER 4 CONTRACT:
    - success: True/False
    - If success: order_id, eta, delivery_mode
    - If failed: failure_reason
    """
    success: bool
    order_id: Optional[str] = None
    eta: Optional[str] = None              # e.g., "30 minutes"
    delivery_mode: Optional[str] = None    # "delivery", "pickup", "alternate"
    failure_reason: Optional[FailureReason] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dict for response."""
        if self.success:
            return {
                "success": True,
                "order_id": self.order_id,
                "eta": self.eta,
                "delivery_mode": self.delivery_mode
            }
        else:
            return {
                "success": False,
                "failure_reason": self.failure_reason.to_dict() if self.failure_reason else None
            }


@dataclass
class ExecutionPayload:
    """
    Payload prepared by domain, used by execution handler.
    
    🔒 Created by domain.prepare_execution()
    🔒 Consumed by execution handler
    """
    domain: str
    payload: Dict[str, Any]
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dict."""
        return {
            "domain": self.domain,
            "payload": self.payload
        }