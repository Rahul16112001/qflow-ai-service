"""
API Response Models — Phase 10.
"""

from pydantic import BaseModel, Field
from typing import Any, List, Optional


class MessageResponse(BaseModel):
    action: str
    state: str
    phase: Optional[str] = None
    message_context: Optional[str] = None
    data: Optional[Any] = None
    execution_id: Optional[str] = None
    execution_payload: Optional[Any] = None


class ExecutionResultResponse(BaseModel):
    action: str
    state: str
    phase: Optional[str] = None
    user_response: Optional[Any] = None


class ContextResponse(BaseModel):
    state: str
    phase: Optional[str] = None
    slots: Optional[Any] = None
    lifecycle_status: Optional[str] = None
    attempt: int = 0

from typing import List

class TimelineEvent(BaseModel):
    event_type: str
    from_value: Optional[str] = Field(None, alias="from")
    to: Optional[str] = None
    execution_id: Optional[str] = None
    timestamp: float

    model_config = {"populate_by_name": True}


class TimelineResponse(BaseModel):
    events: List[TimelineEvent]


class ContextV1Response(BaseModel):
    state: str
    phase: Optional[str] = None
    slots: Optional[Any] = None
    last_execution_id: Optional[str] = None


class ExecutionV1Response(BaseModel):
    execution_id: Optional[str] = None
    lifecycle_status: Optional[str] = None
    execution_mode: str = "SINGLE_DOMAIN"
    attempt: int = 0
    started_at: Optional[float] = None
    in_progress: bool = False