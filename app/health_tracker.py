from typing import Dict, List, Optional
from datetime import datetime, timedelta

class HealthTracker:
    """
    Health & Nutrition Intelligence
    Tracks calories, suggests healthier options
    """
    
    def __init__(self):
        self.daily_goals = {
            "calories": 2000,
            "protein": 50,  # grams
            "carbs": 250,
            "fat": 70
        }
    
    def calculate_daily_intake(self, chat_id: str, orders_today: List[Dict]) -> Dict:
        """
        Calculate total calories/nutrition for today
        """
        total_calories = 0
        total_protein = 0
        total_carbs = 0
        total_fat = 0
        
        for order in orders_today:
            items = order.get("items", [])
            for item in items:
                total_calories += item.get("calories", 0)
                # TODO: Add detailed nutrition tracking
        
        return {
            "calories": total_calories,
            "protein": total_protein,
            "carbs": total_carbs,
            "fat": total_fat,
            "percentage_of_goal": round((total_calories / self.daily_goals["calories"]) * 100, 1)
        }
    
    def get_health_warning(self, chat_id: str, proposed_item: Dict, current_intake: Dict) -> Optional[str]:
        """
        Warn if order will exceed daily goals
        """
        item_calories = proposed_item.get("calories", 0)
        current_calories = current_intake.get("calories", 0)
        total_would_be = current_calories + item_calories
        
        if total_would_be > self.daily_goals["calories"] * 1.2:  # 20% over
            excess = total_would_be - self.daily_goals["calories"]
            return f"⚠️ This will put you {int(excess)} calories over your daily goal. Want a lighter option?"
        
        return None
    
    def suggest_healthier_alternative(self, item: Dict, menu: List[Dict]) -> Optional[Dict]:
        """
        Find healthier version of requested item
        """
        item_calories = item.get("calories", 0)
        category = item.get("category", "")
        
        # Find items in same category with fewer calories
        alternatives = []
        for menu_item in menu:
            if menu_item.get("category") == category:
                menu_calories = menu_item.get("calories", 0)
                if menu_calories < item_calories:
                    alternatives.append({
                        "item": menu_item,
                        "calorie_savings": item_calories - menu_calories
                    })
        
        # Return best alternative
        if alternatives:
            alternatives.sort(key=lambda x: x["calorie_savings"], reverse=True)
            best = alternatives[0]
            return {
                "name": best["item"]["name"],
                "calories": best["item"]["calories"],
                "savings": best["calorie_savings"],
                "message": f"Try {best['item']['name']} instead? Saves you {best['calorie_savings']} calories!"
            }
        
        return None
    
    def generate_health_insight(self, chat_id: str, user_profile: Dict) -> str:
        """
        Generate health-related insight/tip
        """
        total_orders = user_profile.get("total_orders", 0)
        
        if total_orders >= 10:
            return "💪 You've ordered 10+ times! Track your nutrition to stay healthy."
        
        return "🥗 Want to see calorie info with each order? I can help you stay healthy!"

# Singleton
health_tracker = HealthTracker()