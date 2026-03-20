from datetime import datetime, timedelta
from typing import Dict, List, Optional

class ProactiveEngine:
    """
    Proactive Intelligence System
    Suggests BEFORE user asks
    """
    
    def __init__(self):
        self.user_routines = {}
    
    def detect_routine_pattern(self, chat_id: str, user_profile: Dict) -> Optional[Dict]:
        """
        Detect if user orders at same time regularly
        """
        order_times = user_profile.get("patterns", {}).get("usual_order_times", [])
        
        if len(order_times) < 3:
            # Not enough data
            return None
        
        # Check if current time matches routine
        current_hour = datetime.now().hour
        
        from collections import Counter
        time_counter = Counter(order_times)
        most_common_hour, frequency = time_counter.most_common(1)[0]
        
        # If user usually orders at this hour
        if current_hour == most_common_hour and frequency >= 3:
            return {
                "type": "routine_time",
                "hour": most_common_hour,
                "frequency": frequency,
                "should_suggest": True
            }
        
        return None
    
    def check_for_upcoming_events(self, chat_id: str, user_profile: Dict) -> Optional[Dict]:
        """
        Check if there's an upcoming event (birthday, anniversary, etc.)
        """
        # TODO: Implement calendar integration
        # For now, check for patterns
        
        current_date = datetime.now()
        day_of_week = current_date.weekday()
        
        # Example: If it's Friday and user usually orders for guests on Friday
        if day_of_week == 4:  # Friday
            # Check if user has pattern of Friday orders
            return {
                "type": "weekly_pattern",
                "event": "Friday evening",
                "should_suggest": True,
                "suggestion": "Usual Friday order?"
            }
        
        return None
    
    def should_send_proactive_message(self, chat_id: str, user_profile: Dict) -> Optional[Dict]:
        """
        Decide if system should proactively message user
        """
        # Check routine pattern
        routine = self.detect_routine_pattern(chat_id, user_profile)
        if routine and routine.get("should_suggest"):
            return {
                "trigger": "routine",
                "message": "Hey! It's your usual lunch time. Want to order your regular?",
                "data": routine
            }
        
        # Check for events
        event = self.check_for_upcoming_events(chat_id, user_profile)
        if event and event.get("should_suggest"):
            return {
                "trigger": "event",
                "message": event.get("suggestion"),
                "data": event
            }
        
        return None
    
    def generate_proactive_suggestion(
        self, 
        trigger_type: str,
        user_profile: Dict
    ) -> str:
        """
        Generate proactive message text
        """
        favorites = user_profile.get("preferences", {}).get("favorite_items", [])
        
        if trigger_type == "routine":
            if favorites:
                return f"Hey! Lunch time 🍽️ Want your usual {favorites[0]}?"
            else:
                return "Hey! Lunch time 🍽️ Should I suggest something?"
        
        elif trigger_type == "event":
            return "Bhai Friday hai! Party ka mood? 🎉 Order lagau?"
        
        elif trigger_type == "budget_alert":
            return "Heads up! You've spent ₹2000 this week. Want to order something budget-friendly today?"
        
        return "Hey! Need anything? 😊"

# Singleton
proactive_engine = ProactiveEngine()