"""
app/core/response/response_schemas.py

Phase 12.7 — Response Schemas

Pure data — defines standard response structure.
No logic, no imports from system.

Exports:
  SuccessResponse  — TypedDict for success
  ErrorResponse    — TypedDict for error
  success_response() — constructor helper
  error_response()   — constructor helper
"""

from typing import TypedDict, Union, Literal


class SuccessResponse(TypedDict):
    success: Literal[True]       # always True
    tool:    str
    data:    Union[dict, list, None]
    message: str
    error:   None


class ErrorResponse(TypedDict):
    success: Literal[True]        # always False
    tool:    str
    data:    None
    message: None
    error:   str


ToolResponse = Union[SuccessResponse, ErrorResponse]


def success_response(tool: str, data: Union[dict, list, None], message: str) -> SuccessResponse:
    """
    Build a standard success response dict.

    Args:
        tool:    Tool name
        data:    Raw result data from tool
        message: Human-readable AI summary

    Returns plain dict — no logic.
    """
    tool = tool or "unknown"
    return {
        "success": True,
        "tool":    tool,
        "data":    data,
        "message": message,
        "error":   None,
    }


def error_response(tool: str, error: str) -> ErrorResponse:
    """
    Build a standard error response dict.

    Args:
        tool:  Tool name
        error: Error message string

    Returns plain dict — no logic.
    """
    tool = tool or "unknown"
    return {
        "success": False,
        "tool":    tool,
        "data":    None,
        "message": None,
        "error":   error,
    }