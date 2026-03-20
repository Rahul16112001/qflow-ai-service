from datetime import datetime
from typing import Dict, List, Optional
import json

class UserProfile:
    """
    Manages user profiles with learning capabilities
    Stores: preferences, history, patterns, behavior
    """
    
    def __init__(self):
        # In-memory storage (we'll connect to DB later)
        self.profiles = {}
    
    def get_or_create_profile(self, chat_id: str) -> Dict:
        """Get existing profile or create new one"""
        if chat_id not in self.profiles:
            self.profiles[chat_id] = self._create_new_profile(chat_id)
        return self.profiles[chat_id]
    
    def _create_new_profile(self, chat_id: str) -> Dict:
        """Create new user profile"""
        return {
            "chat_id": chat_id,
            "created_at": datetime.now().isoformat(),
            "total_orders": 0,
            "preferences": {
                "favorite_items": [],
                "dietary": "none",  # veg, non-veg, vegan
                "spice_level": "medium",
                "budget_range": "medium",  # low, medium, high
                "allergies": []
            },
            "patterns": {
                "usual_order_times": [],
                "weekday_preferences": {},
                "weekend_preferences": {},
                "order_frequency": "occasional"  # occasional, regular, frequent
            },
            "behavior": {
                "avg_order_value": 0,
                "last_order_date": None,
                "preferred_categories": [],
                "mood_food_map": {}  # stressed -> ice_cream
            },
            "context": {
                "last_conversation": [],
                "current_intent": None,
                "pending_items": []
            },
            "learning": {
                "accepted_suggestions": 0,
                "rejected_suggestions": 0,
                "rating_average": 0,
                "feedback_count": 0
            }
        }
    
    def update_order_history(self, chat_id: str, order_data: Dict):
        """Update profile when user places order"""
        profile = self.get_or_create_profile(chat_id)
        
        # Update total orders
        profile["total_orders"] += 1
        
        # Update favorite items
        items = order_data.get("items", [])
        for item in items:
            if item not in profile["preferences"]["favorite_items"]:
                profile["preferences"]["favorite_items"].append(item)
            # Keep only top 10 favorites
            if len(profile["preferences"]["favorite_items"]) > 10:
                profile["preferences"]["favorite_items"].pop(0)
        
        # Update order value
        order_value = order_data.get("total_amount", 0)
        current_avg = profile["behavior"]["avg_order_value"]
        total_orders = profile["total_orders"]
        new_avg = ((current_avg * (total_orders - 1)) + order_value) / total_orders
        profile["behavior"]["avg_order_value"] = round(new_avg, 2)
        
        # Update last order date
        profile["behavior"]["last_order_date"] = datetime.now().isoformat()
        
        # Update time patterns
        current_hour = datetime.now().hour
        profile["patterns"]["usual_order_times"].append(current_hour)
        
        return profile
    
    def get_favorite_items(self, chat_id: str, limit: int = 5) -> List[str]:
        """Get user's favorite items"""
        profile = self.get_or_create_profile(chat_id)
        favorites = profile["preferences"]["favorite_items"]
        return favorites[-limit:] if favorites else []
    
    def get_budget_range(self, chat_id: str) -> str:
        """Get user's typical budget range"""
        profile = self.get_or_create_profile(chat_id)
        avg_value = profile["behavior"]["avg_order_value"]
        
        if avg_value == 0:
            return "medium"
        elif avg_value < 200:
            return "low"
        elif avg_value < 500:
            return "medium"
        else:
            return "high"
    
    def is_regular_customer(self, chat_id: str) -> bool:
        """Check if user is a regular customer"""
        profile = self.get_or_create_profile(chat_id)
        return profile["total_orders"] >= 5
    
    def get_ordering_time_pattern(self, chat_id: str) -> Dict:
        """Analyze when user usually orders"""
        profile = self.get_or_create_profile(chat_id)
        times = profile["patterns"]["usual_order_times"]
        
        if not times:
            return {"pattern": "unknown"}
        
        # Find most common hour
        from collections import Counter
        time_counter = Counter(times)
        most_common_hour = time_counter.most_common(1)[0][0]
        
        # Determine meal type
        if 7 <= most_common_hour < 11:
            meal_type = "breakfast"
        elif 12 <= most_common_hour < 16:
            meal_type = "lunch"
        elif 19 <= most_common_hour < 23:
            meal_type = "dinner"
        else:
            meal_type = "snack"
        
        return {
            "pattern": "regular",
            "usual_hour": most_common_hour,
            "meal_type": meal_type
        }
    
    def update_suggestion_feedback(self, chat_id: str, accepted: bool):
        """Track if user accepted AI suggestion"""
        profile = self.get_or_create_profile(chat_id)
        
        if accepted:
            profile["learning"]["accepted_suggestions"] += 1
        else:
            profile["learning"]["rejected_suggestions"] += 1
        
        return profile
    
    def get_suggestion_success_rate(self, chat_id: str) -> float:
        """Calculate how often user accepts suggestions"""
        profile = self.get_or_create_profile(chat_id)
        accepted = profile["learning"]["accepted_suggestions"]
        rejected = profile["learning"]["rejected_suggestions"]
        
        total = accepted + rejected
        if total == 0:
            return 0.5  # Default 50%
        
        return round(accepted / total, 2)
    
    def save_conversation_context(self, chat_id: str, message: str, intent: str):
        """Save conversation for context"""
        profile = self.get_or_create_profile(chat_id)
        
        conversation = profile["context"]["last_conversation"]
        conversation.append({
            "message": message,
            "intent": intent,
            "timestamp": datetime.now().isoformat()
        })
        
        # Keep only last 10 messages
        if len(conversation) > 10:
            profile["context"]["last_conversation"] = conversation[-10:]
        
        profile["context"]["current_intent"] = intent
        
        return profile

# Singleton instance
user_profile_manager = UserProfile()