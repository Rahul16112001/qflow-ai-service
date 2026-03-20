import spacy
from typing import Dict, List, Tuple
import re

class IntentClassifier:
    """
    Advanced Intent Classification with Hinglish support
    Now with: context awareness, entity extraction, sentiment
    """
    
    def __init__(self):
        # Load spaCy model
        self.nlp = spacy.load("en_core_web_sm")
        
        # Expanded intent patterns (including Hinglish)
        self.intent_patterns = {
            "ORDER": [
                # English
                "order", "want", "need", "get me", "send", "deliver", "buy",
                # Hinglish
                "mangwa", "chahiye", "de do", "bhej do", "laga do", "order karo",
                # Hindi
                "खाना", "मंगवा", "चाहिए"
            ],
            "MENU": [
                # English
                "menu", "show", "list", "items", "dishes", "available", "what do you have",
                # Hinglish
                "kya hai", "dikhao", "batao", "options", "menu dikhao",
                # Hindi
                "क्या है", "दिखाओ"
            ],
            "RECOMMEND": [
                # English
                "suggest", "recommend", "best", "popular", "famous", "what should i",
                # Hinglish
                "kya loon", "suggest karo", "accha", "best kya hai", "kya mangwau",
                # Hindi
                "सुझाव", "अच्छा"
            ],
            "TRACK": [
                # English
                "where", "status", "track", "eta", "time", "when will",
                # Hinglish
                "kahan hai", "pahuncha", "kitna time", "kab aayega",
                # Hindi
                "कहाँ है", "कब"
            ],
            "CANCEL": [
                # English
                "cancel", "stop", "abort", "remove", "don't want",
                # Hinglish
                "cancel karo", "nahi chahiye", "band karo", "mat bhejo",
                # Hindi
                "रद्द", "नहीं"
            ],
            "HELP": [
                # English
                "help", "how", "support", "problem", "issue",
                # Hinglish
                "madad", "kaise", "help karo", "problem hai",
                # Hindi
                "मदद", "समस्या"
            ],
            "GREETING": [
                # English
                "hi", "hello", "hey", "good morning", "good evening",
                # Hinglish
                "namaste", "kya haal", "kaise ho", "sup",
                # Hindi
                "नमस्ते", "हाय"
            ],
            "THANKS": [
                # English
                "thanks", "thank you", "appreciate", "great",
                # Hinglish
                "shukriya", "dhanyavaad", "badiya", "accha",
                # Hindi
                "धन्यवाद", "शुक्रिया"
            ]
        }
        
        # Quantity patterns
        self.quantity_patterns = [
            r'(\d+)\s*(pizza|burger|biryani|roti|naan)',
            r'(one|two|three|four|five|ek|do|teen|char|panch)\s*(\w+)'
        ]
    
    def classify(self, text: str) -> Dict:
        """
        Advanced intent classification
        Returns: intent, confidence, entities, sentiment
        """
        text_lower = text.lower().strip()

        # 🔹 Orchestrator control intents (for state machine testing)
        orchestrator_intents = [
            "start_task",
            "execute",
            "finish",
            "retry",
            "cancel",
            "system_failure"
        ]

        if text_lower in orchestrator_intents:
            return {
                "intent": text_lower,
                "confidence": 1.0,
                "text": text,
                "matched_patterns": ["direct_orchestrator_command"]
            }
        
        # Check each intent pattern
        intent_scores = {}
        
        for intent, patterns in self.intent_patterns.items():
            score = 0
            matched_patterns = []
            
            for pattern in patterns:
                if pattern in text_lower:
                    score += 1
                    matched_patterns.append(pattern)
            
            if score > 0:
                intent_scores[intent] = {
                    "score": score,
                    "patterns": matched_patterns
                }
        
        # Get highest scoring intent
        if intent_scores:
            best_intent = max(intent_scores, key=lambda x: intent_scores[x]["score"])
            max_score = intent_scores[best_intent]["score"]
            
            # Calculate confidence (0.5 to 0.95)
            confidence = min(0.95, 0.5 + (max_score * 0.15))
            
            return {
                "intent": best_intent,
                "confidence": round(confidence, 2),
                "text": text,
                "matched_patterns": intent_scores[best_intent]["patterns"]
            }
        
        # Default to UNKNOWN
        return {
            "intent": "UNKNOWN",
            "confidence": 0.3,
            "text": text,
            "matched_patterns": []
        }
    
    def extract_entities(self, text: str) -> Dict:
        """
        Extract entities: items, quantities, modifiers
        """
        doc = self.nlp(text)
        
        entities = {
            "items": [],
            "quantities": [],
            "modifiers": [],
            "numbers": []
        }
        
        # Extract using spaCy
        for token in doc:
            if token.pos_ == "NOUN" and len(token.text) > 2:
                entities["items"].append(token.text.lower())
            elif token.pos_ == "NUM":
                entities["numbers"].append(token.text)
            elif token.pos_ == "ADJ":
                entities["modifiers"].append(token.text.lower())
        
        # Extract quantities using regex
        for pattern in self.quantity_patterns:
            matches = re.findall(pattern, text.lower())
            for match in matches:
                if len(match) == 2:
                    qty, item = match
                    entities["quantities"].append(qty)
                    if item not in entities["items"]:
                        entities["items"].append(item)
        
        # Clean up duplicates
        entities["items"] = list(set(entities["items"]))
        entities["modifiers"] = list(set(entities["modifiers"]))
        
        return entities
    
    def detect_sentiment(self, text: str) -> str:
        """
        Detect user sentiment/mood
        """
        text_lower = text.lower()
        
        # Positive indicators
        positive = ["good", "great", "awesome", "happy", "nice", "love", "excellent",
                   "accha", "mast", "badhiya", "zabardast", "perfect"]
        
        # Negative indicators  
        negative = ["bad", "sad", "angry", "upset", "hate", "terrible", "worst",
                   "bura", "ganda", "bekaar", "problem", "issue"]
        
        # Urgent indicators
        urgent = ["urgent", "asap", "quick", "fast", "immediately", "abhi", "jaldi", "turant"]
        
        # Confused indicators
        confused = ["confused", "don't know", "not sure", "maybe", "samajh nahi aaya"]
        
        positive_count = sum(1 for word in positive if word in text_lower)
        negative_count = sum(1 for word in negative if word in text_lower)
        urgent_count = sum(1 for word in urgent if word in text_lower)
        confused_count = sum(1 for word in confused if word in text_lower)
        
        if urgent_count > 0:
            return "urgent"
        elif confused_count > 0:
            return "confused"
        elif positive_count > negative_count:
            return "positive"
        elif negative_count > positive_count:
            return "negative"
        else:
            return "neutral"
    
    def is_question(self, text: str) -> bool:
        """Check if text is a question"""
        question_words = ["what", "how", "when", "where", "why", "which", 
                         "kya", "kaise", "kab", "kahan", "kyu", "kaun"]
        
        text_lower = text.lower()
        return any(word in text_lower for word in question_words) or text.endswith("?")
    
    def extract_time_preference(self, text: str) -> Dict:
        """Extract time-related preferences"""
        text_lower = text.lower()
        
        time_indicators = {
            "breakfast": ["morning", "breakfast", "subah", "nashta"],
            "lunch": ["lunch", "dopahar", "afternoon"],
            "dinner": ["dinner", "evening", "night", "shaam", "raat"],
            "now": ["now", "abhi", "immediately", "jaldi"]
        }
        
        for time_type, indicators in time_indicators.items():
            if any(ind in text_lower for ind in indicators):
                return {"preference": time_type, "found": True}
        
        return {"preference": None, "found": False}

# Singleton instance
intent_classifier = IntentClassifier()