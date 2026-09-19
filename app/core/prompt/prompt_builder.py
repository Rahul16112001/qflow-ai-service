"""
app/core/prompt/prompt_builder.py

Phase 12.85 — PromptBuilder

Assembles final LLM prompt packet from system state.
Combines system prompt, conversation history, tools, and context.

Locked output format:
{
    "messages": [
        {"role": "system",    "content": system_prompt},
        {"role": "user",      "content": "..."},
        {"role": "assistant", "content": "..."},
    ],
    "tools":   [ ...OpenAI schemas... ],
    "context": {
        "execution_id": "...",
        "active_shop":  "...",
        "active_order": "...",
    }
}

🔒 RULES:
- Never raises on any method
- Slots not exposed to LLM — context contains minimal fields only
- Singleton created in bootstrap — needs injected dependencies
"""

import logging
from app.config import config
from app.core.prompt.system_prompt import (
    BASE_SYSTEM_PROMPT,
    DOMAIN_PROMPT_EXTENSIONS,
)

logger = logging.getLogger("prompt_builder")


class PromptBuilder:
    """
    Assembles LLM prompt packet from current system state.

    Receives conversation context and tool registry via constructor.
    Called by Phase 13 LLM integration before every AI call.
    """

    def __init__(
        self,
        conversation_context_service=None,
        tool_registry=None,
        domain: str = "food",
        memory_retriever=None,
        behavior_service=None,
        recommendation_service=None,
    ) -> None:
        self._conversation_context_service = conversation_context_service
        self._tool_registry = tool_registry
        self._domain = domain or "food"
        self._memory_retriever = memory_retriever
        self._behavior_service = behavior_service
        self._recommendation_service = recommendation_service

    def get_system_prompt(self, domain: str = None) -> str:
        """
        Build system prompt for domain.

        Combines BASE_SYSTEM_PROMPT + domain extension.
        Falls back to "default" if domain not found.
        Falls back to BASE_SYSTEM_PROMPT on any failure.

        Never raises.
        """
        try:
            domain = (domain or self._domain or "food").strip()
            extension = DOMAIN_PROMPT_EXTENSIONS.get(domain)
            if extension is None:
                extension = DOMAIN_PROMPT_EXTENSIONS.get("default", "")
            return f"{BASE_SYSTEM_PROMPT}\n{extension}".strip()
        except Exception as e:
            logger.warning("prompt_builder: get_system_prompt failed: %s", str(e))
            return BASE_SYSTEM_PROMPT

    @staticmethod
    def _build_memory_block(memory_context: dict) -> str:
        """
        Build formatted memory string for LLM context.
        Pure function — no side effects. Never raises.
        """
        try:
            if not isinstance(memory_context, dict):
                return ""

            lines = []

            prefs = memory_context.get("preferences") or []
            for p in prefs:
                if isinstance(p, dict) and p.get("key") and p.get("value"):
                    lines.append(
                        f"{p.get('memory_type', 'preference')} "
                        f"{p['key']}: {p['value']}"
                    )

            orders = memory_context.get("recent_orders") or []
            for o in orders:
                if isinstance(o, dict) and o.get("items"):
                    items = o["items"]
                    if isinstance(items, list):
                        item_str = ", ".join(
                            f"{i.get('name', '?')} x{i.get('qty', 1)}"
                            for i in items
                            if isinstance(i, dict)
                        )
                        if item_str:
                            lines.append(f"Recent order: {item_str}")

            behaviors = memory_context.get("behaviors") or []
            shop_visits = {}
            for b in behaviors:
                if isinstance(b, dict) and b.get("event_type") == "shop_visit":
                    data = b.get("data") or {}
                    shop_id = data.get("shop_id") if isinstance(data, dict) else None
                    if shop_id:
                        shop_visits[shop_id] = shop_visits.get(shop_id, 0) + 1
            for shop_id, count in shop_visits.items():
                lines.append(f"Frequent shop: {shop_id} (visited {count}x)")

            semantic = memory_context.get("semantic") or []
            for s in semantic:
                if isinstance(s, dict) and s.get("content"):
                    lines.append(f"Context: {s['content']}")

            if not lines:
                return ""

            return (
                "[User Memory]\n"
                + "\n".join(lines)
                + "\n[End User Memory]"
            )

        except Exception:
            return ""
        
    @staticmethod
    def _build_identity_block(identity_context: dict) -> str:
        try:
            if not isinstance(identity_context, dict) or not identity_context:
                return ""

            lines = []

            role = identity_context.get("role")
            if isinstance(role, str) and role:
                lines.append(f"role: {role}")

            identity_type = identity_context.get("identity_type")
            if isinstance(identity_type, str) and identity_type:
                lines.append(f"identity_type: {identity_type}")

            # Shop context injection — grounds LLM to current shop
            if identity_type == "shop":
                tenant_id = identity_context.get("tenant_id")
                if isinstance(tenant_id, str) and tenant_id:
                    lines.append(f"shop_id: {tenant_id}")
                    lines.append(
                        "RULE: You are in SHOP MODE. "
                        "You MUST NOT search, mention, or recommend any other shop. "
                        "You MUST only use this shop's menu and tools. "
                        "If an item is unavailable, ask for clarification instead of switching shops."
                    )

            if not lines:
                return ""

            return (
                "[Identity Context]\n"
                + "\n".join(lines)
                + "\n[End Identity Context]"
            )

        except Exception:
            return ""

    @staticmethod
    def _build_recommendation_block(recommendations: list) -> str:
        """
        Build formatted recommendation string for LLM context.
        Pure function — no side effects. Never raises.
        """
        try:
            if not isinstance(recommendations, list) or not recommendations:
                return ""

            lines = []
            for rec in recommendations:
                if not isinstance(rec, dict):
                    continue
                rec_type  = rec.get("type")
                rec_value = rec.get("value")
                if isinstance(rec_type, str) and isinstance(rec_value, str):
                    lines.append(f"{rec_type}: {rec_value}")

            if not lines:
                return ""

            return (
                "[Recommendations]\n"
                + "\n".join(lines)
                + "\n[End Recommendations]"
            )

        except Exception:
            return ""        

    def build(self, identity, domain: str = None, identity_context: dict = None) -> dict:
        """
        Assemble full LLM prompt packet for identity.

        Steps:
          1. Get system prompt for domain
          2. Get conversation context
          3. Build messages list — system first, then turns
          4. Get tool schemas from registry
          5. Assemble and return prompt packet

        Args:
            identity: UserIdentity
            domain:   Domain override — uses constructor default if None

        Returns prompt packet dict. Never raises.
        """
        try:
            domain = (domain or self._domain or "food").strip()

            # ── 0. Identity context ───────────────────────────────────────────
            identity_context = identity_context or {}
            identity_type    = identity_context.get("identity_type", "user")

            # ── 1. System prompt ──────────────────────────────────────────────
            system_prompt = self.get_system_prompt(domain)

            # ── 2. Conversation context ───────────────────────────────────────
            ctx = {}
            if self._conversation_context_service is not None:
                ctx = self._conversation_context_service.get_context(identity)
            if not isinstance(ctx, dict):
                ctx = {}

            # ── 3. Build messages ─────────────────────────────────────────────
            messages = [{"role": "system", "content": str(system_prompt)}]

            # ── 3a. Memory block — injected after system prompt ───────────────
            memory_context = {}
            if self._memory_retriever is not None:
                try:
                    history = ctx.get("conversation_history", [])
                    query = ""
                    for turn in reversed(history):
                        if (
                            isinstance(turn, dict)
                            and turn.get("role") == "user"
                            and isinstance(turn.get("content"), str)
                        ):
                            query = turn["content"].strip()
                            break
                    memory_context = self._memory_retriever.retrieve(identity, query)
                    memory_context = memory_context if isinstance(memory_context, dict) else {}
                    memory_block = self._build_memory_block(memory_context)
                    if memory_block:
                        messages.append({
                            "role":    "system",
                            "content": memory_block,
                        })

                except Exception as e:
                        logger.warning(
                            "prompt_builder: memory retrieval failed: %s", str(e)
                        )

            # ── 3b. Behavior block ────────────────────────────────────────────
            profile = None
            if self._behavior_service is not None:
                try:
                    profile = self._behavior_service.get_profile(
                        identity, memory_context
                    )
                    if profile is not None:
                        behavior_block = self._behavior_service.build_prompt_block(
                            profile
                        )
                        if behavior_block:
                            messages.append({
                                "role":    "system",
                                "content": behavior_block,
                            })
                except Exception as be:
                    logger.warning(
                        "prompt_builder: behavior block failed: %s",
                        str(be),
                    )

            # ── 3c. Identity block ────────────────────────────────────────────
            try:
                identity_block = self._build_identity_block(identity_context)
                if identity_block:
                    messages.append({
                        "role":    "system",
                        "content": identity_block,
                    })
            except Exception as ie:
                logger.warning(
                    "prompt_builder: identity block failed: %s",
                    str(ie),
                )

            # ── 3d. Recommendation block ──────────────────────────────────────
            if self._recommendation_service is not None:
                try:
                    recommendations = self._recommendation_service.get_recommendations(
                        memory_context,
                        profile,
                    )
                    rec_block = self._build_recommendation_block(recommendations)
                    if rec_block:
                        messages.append({
                            "role":    "system",
                            "content": rec_block,
                        })
                except Exception as err:
                    logger.warning(
                        "prompt_builder: recommendation block failed: %s",
                        str(err),
                    )    

            # ── Trim history to max turns ─────────────────────────────────────
            history = ctx.get("conversation_history", [])
            if isinstance(history, list):
                max_turns = getattr(config, "PROMPT_MAX_HISTORY_TURNS", 20)
                if not isinstance(max_turns, int) or max_turns <= 0:
                    max_turns = 20
                history = history[-max_turns:]

            for turn in history:
                if (
                    isinstance(turn, dict)
                    and turn.get("role") in ("user", "assistant")
                    and isinstance(turn.get("content"), str)
                ):
                    messages.append({
                        "role":    turn["role"],
                        "content": turn["content"],
                    })

            # ── 4. Tool schemas — filtered by identity_type ───────────────────
            tools = []
            if self._tool_registry is not None:
                try:
                    raw_tools = (
                        self._tool_registry.filter_tools(identity_type)
                        if hasattr(self._tool_registry, "filter_tools")
                        else self._tool_registry.list_tools()
                    ) or []

                    raw_tools = list(raw_tools)

                    if not isinstance(raw_tools, list):
                        raw_tools = []
                    tools = [
                        {"type": "function", "function": t}
                        for t in raw_tools
                        if isinstance(t, dict)
                        and isinstance(t.get("name"), str)
                        and isinstance(t.get("parameters"), dict)
                    ]
                except Exception as e:
                    logger.warning(
                        "prompt_builder: tool schema retrieval failed: %s", str(e)
                    )
                    tools = []

            # ── 5. Assemble packet ────────────────────────────────────────────
            return {
                "messages": messages,
                "tools":    tools,
                "context":  {
                    "execution_id": ctx.get("execution_id"),
                    "active_shop":  ctx.get("active_shop"),
                    "active_order": ctx.get("active_order"),
                },
            }

        except Exception as e:
            logger.warning("prompt_builder: build failed: %s", str(e))
            return {
                "messages": [{"role": "system", "content": BASE_SYSTEM_PROMPT}],
                "tools":    [],
                "context":  {},
            }