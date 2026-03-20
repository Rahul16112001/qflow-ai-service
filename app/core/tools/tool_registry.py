"""
app/core/tools/tool_registry.py

Phase 12.6 — ToolRegistry

Central registry of available tools.
Stores schemas only — no handlers.
Used by ToolGuard for validation and by LLM for tool discovery.

🔒 RULES:
- Never raises
- Singleton at module level: tool_registry
"""

import logging
from app.core.tools.tool_schemas import TOOL_SCHEMA_MAP, TOOL_SCHEMAS

logger = logging.getLogger("tool_registry")


class ToolRegistry:
    """
    Schema registry for all available tools.

    Provides tool discovery and schema lookup.
    Does not store handlers — routing is ToolRouter's responsibility.
    """

    def __init__(self) -> None:
        self._schemas = TOOL_SCHEMA_MAP

    def get_schema(self, tool_name: str) -> dict | None:
        """
        Return schema dict for tool_name.
        Returns None if not found.
        Never raises.
        """
        try:
            tool_name = tool_name.strip()
            schema = self._schemas.get(tool_name)
            return schema.copy() if schema else None
        except Exception as e:
            logger.warning("tool_registry: get_schema failed tool=%s: %s", tool_name, str(e))
            return None

    def is_valid_tool(self, tool_name: str) -> bool:
        """
        Return True if tool_name exists in registry.
        Never raises.
        """
        try:
            tool_name = tool_name.strip()
            return tool_name in self._schemas
        except Exception as e:
            logger.warning("tool_registry: is_valid_tool failed tool=%s: %s", tool_name, str(e))
            return False

    def list_tools(self) -> list:
        """
        Return all tool schemas.
        Used by LLM to discover available tools.
        Never raises.
        """
        try:
            return [schema.copy() for schema in TOOL_SCHEMAS]
        except Exception as e:
            logger.warning("tool_registry: list_tools failed: %s", str(e))
            return []
        
    def filter_tools(self, identity_type: str) -> list:
        """
        Return tool schemas filtered by identity_type.
        Additive only — list_tools() unchanged.

        Current categories:
            "user"  — all 9 current tools
            "shop"  — Phase 20 debt (returns [] for now)
            "owner" — Phase 21 debt (returns [] for now)

        Falls back to list_tools() on any failure.
        Never raises.
        """
        try:
            if not isinstance(identity_type, str):

                logger.info(
                    "tool_registry: returning %d tools for identity_type=%r",
                    len(result := self.list_tools()), identity_type,
                )
                return result
                return self.list_tools()

            identity_type = identity_type.strip().lower()
            logger.info(
                    "tool_registry: filter_tools called identity_type=%r",
                    identity_type,
                )

            if identity_type == "user":

                logger.info(
                    "tool_registry: returning %d tools for identity_type=%r",
                    len(result := self.list_tools()), identity_type,
                )
                return result
                return self.list_tools()

            if identity_type == "shop":
                # Phase 20 debt — shop tools not yet registered
                return list(self.list_tools() or [])


            if identity_type == "owner":
                # Phase 21 debt — owner tools not yet registered
                return list(self.list_tools() or [])


            # Unknown identity_type — safe fallback
            logger.warning(
                "tool_registry: filter_tools unknown identity_type=%r "
                "— falling back to list_tools()",
                identity_type,
            )
            logger.info(
                "tool_registry: returning %d tools for identity_type=%r",
                len(result := self.list_tools()), identity_type,
            )
            return result
            return self.list_tools()

        except Exception as e:
            logger.warning(
                "tool_registry: filter_tools failed: %s", str(e)
            )
            return self.list_tools()    


tool_registry = ToolRegistry()