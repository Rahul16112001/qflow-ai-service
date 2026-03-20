"""
app/api/models/requests.py
API Request Models — Phase 10D.

Pydantic v2 validators enforce boundary constraints.
No orchestrator changes. No repository changes. API layer only.
"""

from pydantic import BaseModel, field_validator, Field, model_validator
from typing import Any, Dict, List, Optional


class MessageRequest(BaseModel):
    intent: Optional[str] = None
    raw_text: Optional[str] = None
    entities: Optional[Dict[str, Any]] = None
    identity_type: Optional[str] = None

    @model_validator(mode="after")
    def validate_intent_or_raw_text(self):
        if not self.intent and not self.raw_text:
            raise ValueError("Either intent or raw_text must be provided")
        return self

    model_config = {"extra": "forbid"}

    @field_validator("intent")
    @classmethod
    def validate_intent(cls, v):
        v = v.strip().lower()
        if not v:
            raise ValueError("intent cannot be empty")
        if len(v) > 100:
            raise ValueError("intent exceeds maximum length of 100 characters")
        return v

    @field_validator("entities")
    @classmethod
    def validate_entities(cls, v):
        if v is None:
            return v
        if not isinstance(v, dict):
            raise ValueError("entities must be a dict")
        if len(v) > 20:
            raise ValueError("entities exceeds maximum of 20 keys")
        cleaned = {}
        for key, val in v.items():
            if not isinstance(key, str):
                raise ValueError("entity keys must be strings")
            if isinstance(val, dict):
                raise ValueError(f"nested dicts not allowed in entities: {key}")
            if isinstance(val, str):
                val = val.strip()
                if len(val) > 500:
                    raise ValueError(f"entity value too long for key: {key}")
            cleaned[key] = val
        return cleaned


class ExecutionResultRequest(BaseModel):
    overall_success: bool
    partial_success: bool = False
    results: List[Dict[str, Any]] = Field(default_factory=list)

    model_config = {"extra": "forbid"}

    @field_validator("results")
    @classmethod
    def validate_results(cls, v):
        if len(v) > 20:
            raise ValueError("results exceeds maximum of 20 items")
        return v