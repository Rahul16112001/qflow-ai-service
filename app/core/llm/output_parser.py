"""
app/core/llm/output_parser.py

Phase 12.95 — Ollama Output Parser

Parse raw Ollama API response into structured dict.
Pure function — no class, no HTTP, no side effects.

Ollama response format:
{
  "message": {
    "role": "assistant",
    "content": "...",
    "tool_calls": [
      {
        "function": {
          "name": "search_shops",
          "arguments": {"query": "pizza", "domain": "food"}
        }
      }
    ]
  }
}

Output format:
{
  "type":      "tool_call" | "text",
  "tool_name": str or None,
  "params":    dict or None,
  "text":      str or None
}

🔒 RULES:
- Pure function — no class, no system imports except json
- Never raises — returns text fallback on any failure
- Single tool call per turn — tool_calls[0] only
  DEBT: multi-call support deferred to Phase 14 Reasoning Engine
- arguments JSON string guard applied — Ollama sometimes returns
  arguments as a JSON string instead of a dict
"""

import json


def parse_ollama_output(response: dict) -> dict:
    """
    Parse raw Ollama API response into structured output dict.

    Args:
        response: Raw JSON response dict from Ollama /api/chat

    Returns structured dict. Never raises.
    Fallback on any failure: {"type": "text", ..., "text": ""}
    """
    try:
        if not isinstance(response, dict):
            return _text_fallback("")

        # ── 1. Extract message ────────────────────────────────────────────────
        message = response.get("message", {})
        if not isinstance(message, dict):
            return _text_fallback("")

        # ── 2. Check tool_calls ───────────────────────────────────────────────
        tool_calls = message.get("tool_calls")
        if isinstance(tool_calls, list) and len(tool_calls) > 0:

            # Single tool call per turn — tool_calls[0] only
            # DEBT: multi-call support deferred to Phase 14
            first_call = tool_calls[0]
            if not isinstance(first_call, dict):
                return _text_fallback(message.get("content", ""))

            fn = first_call.get("function") or {}
            tool_name = fn.get("name")
            if not isinstance(tool_name, str) or not tool_name.strip():
                content = message.get("content")
                return _text_fallback(content if isinstance(content, str) else "")
            tool_name = tool_name.strip()

            # ── 3. Parse arguments — guard JSON string ────────────────────────
            arguments = fn.get("arguments") or {}
            if isinstance(arguments, str):
                try:
                    arguments = json.loads(arguments)
                except Exception:
                    arguments = {}

            arguments = arguments if isinstance(arguments, dict) else {}

            return {
                "type":      "tool_call",
                "tool_name": tool_name,
                "params":    arguments,
                "text":      None,
            }

        # ── 4. Text response ──────────────────────────────────────────────────
        content = message.get("content")
        return _text_fallback(content if isinstance(content, str) else "")

    except Exception:
        return _text_fallback("")


def _text_fallback(text: str) -> dict:
    """Return a safe text response dict."""
    return {
        "type":      "text",
        "tool_name": None,
        "params":    None,
        "text":      text if isinstance(text, str) else "",
    }