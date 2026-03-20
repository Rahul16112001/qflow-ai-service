from typing import Dict, List, Optional
from datetime import datetime

class LearningEngine:
    """
    Self-learning system
    Tracks what works, what doesn't
    Improves recommendations over time
    """
    
    def __init__(self):
        self.feedback_data = {}
        self.suggestion_history = {}
    
    def track_suggestion(
        self, 
        chat_id: str, 
        suggested_item: str, 
        reason: str
    ):
        """Track what was suggested to user"""
        if chat_id not in self.suggestion_history:
            self.suggestion_history[chat_id] = []
        
        self.suggestion_history[chat_id].append({
            "item": suggested_item,
            "reason": reason,
            "timestamp": datetime.now().isoformat(),
            "accepted": None  # Will be updated later
        })
    
    def record_feedback(
        self, 
        chat_id: str, 
        accepted: bool, 
        rating: Optional[int] = None
    ):
        """Record if user accepted suggestion"""
        if chat_id in self.suggestion_history:
            suggestions = self.suggestion_history[chat_id]
            if suggestions:
                # Update last suggestion
                suggestions[-1]["accepted"] = accepted
                if rating:
                    suggestions[-1]["rating"] = rating
    
    def get_success_metrics(self, chat_id: str) -> Dict:
        """Calculate learning metrics"""
        if chat_id not in self.suggestion_history:
            return {
                "total_suggestions": 0,
                "acceptance_rate": 0,
                "avg_rating": 0
            }
        
        suggestions = self.suggestion_history[chat_id]
        total = len(suggestions)
        
        accepted_count = sum(1 for s in suggestions if s.get("accepted") == True)
        ratings = [s.get("rating", 0) for s in suggestions if s.get("rating")]
        
        return {
            "total_suggestions": total,
            "acceptance_rate": round(accepted_count / total, 2) if total > 0 else 0,
            "avg_rating": round(sum(ratings) / len(ratings), 2) if ratings else 0
        }
    
    def analyze_patterns(self, chat_id: str) -> Dict:
        """Analyze user behavior patterns"""
        if chat_id not in self.suggestion_history:
            return {}
        
        suggestions = self.suggestion_history[chat_id]
        
        # Find most accepted suggestion types
        accepted_reasons = {}
        for s in suggestions:
            if s.get("accepted"):
                reason = s.get("reason", "unknown")
                accepted_reasons[reason] = accepted_reasons.get(reason, 0) + 1
        
        # Find best performing reason
        best_reason = max(accepted_reasons, key=accepted_reasons.get) if accepted_reasons else None
        
        return {
            "best_strategy": best_reason,
            "accepted_reasons": accepted_reasons
        }
    
    def should_suggest_aggressively(self, chat_id: str) -> bool:
        """Decide if we should be more proactive"""
        metrics = self.get_success_metrics(chat_id)
        acceptance_rate = metrics.get("acceptance_rate", 0)
        
        # If acceptance rate > 70%, be more proactive
        return acceptance_rate > 0.7
    
    def get_learning_insights(self, chat_id: str) -> str:
        """Generate human-readable insights"""
        metrics = self.get_success_metrics(chat_id)
        patterns = self.analyze_patterns(chat_id)
        
        acceptance = metrics.get("acceptance_rate", 0)
        
        if acceptance > 0.8:
            return "User loves our suggestions! Keep it up! 🔥"
        elif acceptance > 0.5:
            return "Suggestions working well. Fine-tuning... 👍"
        elif acceptance > 0.3:
            return "Learning user preferences... 📊"
        else:
            return "Need to understand user better. Adjusting strategy... 🔄"

# Singleton instance
learning_engine = LearningEngine()