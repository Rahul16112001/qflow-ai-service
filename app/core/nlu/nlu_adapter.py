"""
NLUAdapter — Layer 7 Translation Layer

Translates conversational intent to orchestrator-compatible intent.
Pure translation. No state mutations. No context access.
"""

from typing import Dict, Optional
from app.intent_classifier import intent_classifier
from app.core.domains.domain_registry import domain_registry


class NLUAdapter:
    """
    Bridge between conversational AI and state machine.
    
    Input: Raw user text
    Output: Structured command for orchestrator
    
    Rules:
    - No state mutations
    - No context access
    - No execution calls
    - Pure translation only
    """
    
    # ===== INTENT TRANSLATION TABLE =====
    # Maps classifier intents → orchestrator intents
    INTENT_MAP = {
        "ORDER": "start_task",           # User wants to order
        "CANCEL": "cancel",              # User wants to cancel
        "THANKS": "finish",              # User says thanks (end conversation)
        "GREETING": None,                # Greeting → no engine action
        "MENU": None,                    # Menu request → presentation layer
        "RECOMMEND": None,               # Recommendation → presentation layer
         "TRACK": "order_status",         # Tracking → presentation layer
        "HELP": None,                    # Help → presentation layer
        "UNKNOWN": None                  # Unknown → listen mode
    }

    STOPWORDS = {
    "order", "buy", "add", "want", "need",
    "get", "give", "take", "please", "item"
      }
    
    def __init__(self):
        """Initialize NLU adapter."""
        pass
    
    def parse(self, text: str, context_snapshot: Optional[Dict] = None) -> Dict:
        """
        Parse user text into structured command for orchestrator.
        
        🔒 CRITICAL RULES:
        - No state mutations
        - No context reads
        - No execution calls
        - Pure translation only
        
        Args:
            text: Raw user input
            
        Returns:
            {
                "intent": str | None,           # Orchestrator-compatible
                "entities": dict,               # Structured for orchestrator
                "meta": {
                    "confidence": float,
                    "sentiment": str,
                    "raw_intent": str
                }
            }
        """
        
        # STEP 1: Call existing classifier
        classifier_result = intent_classifier.classify(text)
        raw_intent = classifier_result.get("intent", "UNKNOWN")
        confidence = classifier_result.get("confidence", 0.0)

        # Cancel override: if cancel keyword exists, force CANCEL intent
        text_lower = text.lower()
        if "cancel" in text_lower or "cancel karo" in text_lower:
            raw_intent = "CANCEL"

        if any(x in text_lower for x in ["where is my order", "order status", "track order", "track my order"]):
         raw_intent = "TRACK"    # ← correct  
        
        # STEP 2: Translate to orchestrator intent
        engine_intent = self.INTENT_MAP.get(raw_intent, None)
        
        # STEP 3: Extract entities from classifier
        classifier_entities = intent_classifier.extract_entities(text)
        
        # STEP 4: Detect domain
        domain = self._resolve_domain(classifier_entities, text)
        
        # STEP 5: Structure entities for orchestrator
        structured_entities = self._structure_entities(classifier_entities, domain)

        # STEP 5B: Apply contextual resolution (Layer 8)
        from app.core.nlu.contextual_intent_resolver import contextual_intent_resolver
        engine_intent = contextual_intent_resolver.resolve(text, engine_intent, context_snapshot, structured_entities)

        # STEP 5C: State-aware slot downgrade (Layer 7 correction)
        if (context_snapshot and
            context_snapshot.get("state") == "ACTIVE_TASK" and
            context_snapshot.get("phase") == "COLLECTING_SLOT" and
            engine_intent == "start_task"):
            engine_intent = "slot_data"
        
        # STEP 6: Get sentiment
        sentiment = intent_classifier.detect_sentiment(text)
        
        # STEP 7: Return engine-ready structure
        return {
            "intent": engine_intent,
            "entities": structured_entities,
            "meta": {
                "confidence": confidence,
                "sentiment": sentiment,
                "raw_intent": raw_intent
            }
        }
    
    def _resolve_domain(self, entities: Dict, text: str) -> Optional[str]:
        """
        Detect domain from entities and text.
        
        Uses domain registry vocabulary for deterministic detection.
        
        Args:
            entities: Extracted entities from classifier
            text: Original text (for vocabulary lookup)
            
        Returns:
            "food" | "shoes" | None
        """
        text_lower = text.lower()
        
        # Get all registered domains
        registered_domains = domain_registry.list_domains()
        
        # Check each domain's vocabulary
        for domain_name in registered_domains:
            domain = domain_registry.get_domain(domain_name)
            
            if domain and hasattr(domain, 'vocabulary'):
                vocabulary = domain.vocabulary
                
                # Check if any classifier item matches domain vocabulary (case-insensitive)
                normalized_vocab = [v.lower() for v in vocabulary]
                for item in entities.get("items", []):
                    if item.lower() in normalized_vocab:
                        return domain_name

                # Also check text for domain keywords (case-insensitive)
                for keyword in vocabulary:
                    if keyword.lower() in text_lower:
                        return domain_name
        
        # No domain found
        return None
    
    def _structure_entities(self, classifier_entities: Dict, domain: Optional[str]) -> Dict:
        """
        Convert classifier entities into orchestrator-ready structure.
        
        Args:
            classifier_entities: Raw entities from classifier
            domain: Detected domain
            
        Returns:
            {
                "domain": str | None,
                "task_type": str,
                "items": [{"name": str, "quantity": int}],
                "delivery_type": str | None
            }
        """
        structured = {
            "domain": domain,
            "task_type": "order",
            "items": [],
            "delivery_type": None
        }
        
        # STEP 1: Structure items with quantities
        items = classifier_entities.get("items", [])
        quantities = classifier_entities.get("quantities", [])
        numbers = classifier_entities.get("numbers", [])
        
        # Safe numeric filtering: only use valid digits
        quantity_list = []
        for q in quantities:
            if str(q).isdigit():
                quantity_list.append(q)
        for n in numbers:
            if str(n).isdigit():
                quantity_list.append(n)

        if items and quantity_list:
            for i, item in enumerate(items):
                clean_name = item.lower().strip()
                if clean_name in NLUAdapter.STOPWORDS:
                    continue
                qty = int(quantity_list[i]) if i < len(quantity_list) else 1
                structured["items"].append({
                    "name": clean_name,
                    "quantity": qty
                })
        elif items:
            for item in items:
                clean_name = item.lower().strip()
                if clean_name in NLUAdapter.STOPWORDS:
                    continue
                structured["items"].append({
                    "name": clean_name,
                    "quantity": 1
                })
        
        # STEP 2: Detect delivery type
        # (This could be enhanced with regex patterns)
        structured["delivery_type"] = self._detect_delivery_type(classifier_entities)
        print(f"DEBUG structured_entities: {structured}")
        
        return structured
    
    def _detect_delivery_type(self, entities: Dict) -> Optional[str]:
        """
        Detect delivery preference from entities.
        
        Args:
            entities: Classifier entities
            
        Returns:
            "delivery" | "pickup" | None
        """
        # This is a placeholder for now
        # Could use classifier modifiers or special keywords
        # For now: default to "delivery" if items present
        
        items = entities.get("items", [])
        if items:
            # Default assumption: delivery
            # Could be enhanced with regex or modifier analysis
            return "delivery"
        
        return None