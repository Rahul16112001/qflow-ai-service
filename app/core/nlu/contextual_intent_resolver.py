"""
Layer 8 — Contextual Intent Resolver

Upgrades intent interpretation based on conversation state.

Rules:
- Only overrides intent
- Never mutates entities
- Never mutates slots
- Read-only context snapshot
- Deterministic behavior
"""

from typing import Dict, Optional


class ContextualIntentResolver:
    """
    Resolves ambiguous intents based on orchestrator state.
    
    Rules applied in order:
    1. WAITING_CONFIRMATION → affirmative → confirm
    2. WAITING_CONFIRMATION → negative → cancel
    3. EXECUTING → start_task → None (block re-entry)
    """
    
    # ===== AFFIRMATIVE KEYWORDS =====
    AFFIRMATIVE_KEYWORDS = [
        "yes", "yep", "yeah", "confirm", "ok", "okay", "sure", "alright",
        "haan", "ji", "kar do", "proceed", "go", "continue", "accept"
    ]
    
    # ===== NEGATIVE KEYWORDS =====
    NEGATIVE_KEYWORDS = [
        "no", "nope", "nah", "cancel", "stop", "abort", "don't", "dont",
        "nahi", "mat karo", "band karo", "reject", "decline", "no way"
    ]
    
    def resolve(
        self,
        text: str,
        parsed_intent: Optional[str],
        context_snapshot: Optional[Dict],
        entities=None
    ) -> Optional[str]:
        """
        Resolve/override intent based on context state.
        
        Args:
            text: Original user input
            parsed_intent: Intent from Layer 7 (NLUAdapter)
            context_snapshot: Read-only state snapshot
                {
                    "state": str,
                    "phase": str | None,
                    "slots": dict | None
                }
        
        Returns:
            Corrected intent (may be same as input, or overridden)
            None if intent should be blocked
        
        🔒 RULES:
        - Only override intent, never entities
        - Never mutate context_snapshot
        - Never mutate input parameters
        - Pure function
        """
        
        # If no context, return original intent (stateless mode)
        if context_snapshot is None:
            return parsed_intent
        
        text_lower = text.lower()
        state = context_snapshot.get("state")
        phase = context_snapshot.get("phase")
        
        # ===== RULE 1: WAITING_CONFIRMATION + Affirmative → confirm =====
        if state == "WAITING_CONFIRMATION":
            if self._is_affirmative(text_lower):
                return "confirm"
    
        # ===== RULE 2: WAITING_CONFIRMATION + Negative → cancel =====
        if state == "WAITING_CONFIRMATION":
            if self._is_negative(text_lower):
                return "cancel"
        
        # ===== RULE 3: EXECUTING + start_task → None (block re-entry) =====
        if state == "EXECUTING" and parsed_intent == "start_task":
            return None
        
        # ===== RULE 4: IDLE + UNKNOWN + items + domain → slot_data =====
        if state == "IDLE" and parsed_intent is None:
            items = entities.get("items") if entities else None
            domain = entities.get("domain") if entities else None
            if items and domain:
                return "slot_data"
        
        # No override needed
        return parsed_intent
    
    def _is_affirmative(self, text_lower: str) -> bool:
        """
        Check if text contains affirmative keywords.
        
        Args:
            text_lower: Lowercase text
            
        Returns:
            True if affirmative detected
        """
        for keyword in self.AFFIRMATIVE_KEYWORDS:
            if keyword in text_lower:
                return True
        return False
    
    def _is_negative(self, text_lower: str) -> bool:
        """
        Check if text contains negative keywords.
        
        Args:
            text_lower: Lowercase text
            
        Returns:
            True if negative detected
        """
        for keyword in self.NEGATIVE_KEYWORDS:
            if keyword in text_lower:
                return True
        return False


# Singleton instance
contextual_intent_resolver = ContextualIntentResolver()