from typing import Dict, List, Optional
from datetime import datetime
from app.prisma_connector import prisma_connector


class RecommendationEngine:
    """
    Smart recommendation system
    Based on: time, weather, past orders, mood, budget
    """

    def __init__(self):
        # Sample menu items (we'll connect to real DB later)
        self.menu_items = {
            "breakfast": [
                {"name": "Aloo Paratha", "price": 80, "calories": 350, "type": "veg"},
                {"name": "Poha", "price": 60, "calories": 250, "type": "veg"},
                {"name": "Egg Sandwich", "price": 100, "calories": 300, "type": "non-veg"}
            ],
            "lunch": [
                {"name": "Dal Chawal", "price": 120, "calories": 400, "type": "veg"},
                {"name": "Chicken Curry", "price": 180, "calories": 500, "type": "non-veg"},
                {"name": "Paneer Tikka", "price": 160, "calories": 450, "type": "veg"}
            ],
            "dinner": [
                {"name": "Biryani", "price": 220, "calories": 600, "type": "non-veg"},
                {"name": "Pizza", "price": 300, "calories": 700, "type": "veg"},
                {"name": "Butter Chicken", "price": 250, "calories": 550, "type": "non-veg"}
            ],
            "snack": [
                {"name": "Samosa", "price": 30, "calories": 200, "type": "veg"},
                {"name": "Pakora", "price": 50, "calories": 250, "type": "veg"},
                {"name": "French Fries", "price": 80, "calories": 300, "type": "veg"}
            ]
        }

        # Mood-based recommendations
        self.mood_food_map = {
            "stressed": ["Ice Cream", "Pizza", "Chocolate Cake"],
            "happy": ["Biryani", "Pizza", "Special Thali"],
            "hungry": ["Biryani", "Burger", "Thali"],
            "neutral": ["Dal Chawal", "Roti Sabzi", "Pasta"]
        }

    def get_time_based_recommendations(self) -> List[Dict]:
        """Recommend based on current time"""
        current_hour = datetime.now().hour

        if 7 <= current_hour < 11:
            meal_type = "breakfast"
        elif 12 <= current_hour < 16:
            meal_type = "lunch"
        elif 19 <= current_hour < 23:
            meal_type = "dinner"
        else:
            meal_type = "snack"

        return self.menu_items.get(meal_type, [])

    def get_budget_based_recommendations(self, budget: str, items: List[Dict]) -> List[Dict]:
        """Filter items by budget"""
        if budget == "low":
            max_price = 150
        elif budget == "medium":
            max_price = 300
        else:
            max_price = 1000

        return [item for item in items if item["price"] <= max_price]

    def get_mood_based_recommendations(self, mood: str) -> List[str]:
        """Recommend based on user mood"""
        return self.mood_food_map.get(mood, self.mood_food_map["neutral"])

    def get_personalized_recommendations(
        self,
        user_profile: Dict,
        context: Dict
    ) -> List[Dict]:
        """
        Generate personalized recommendations
        Combines: time, budget, mood, preferences
        """
        recommendations = self.get_time_based_recommendations()

        budget = user_profile.get("preferences", {}).get("budget_range", "medium")
        recommendations = self.get_budget_based_recommendations(budget, recommendations)

        dietary = user_profile.get("preferences", {}).get("dietary", "none")
        if dietary == "veg":
            recommendations = [r for r in recommendations if r["type"] == "veg"]

        favorites = user_profile.get("preferences", {}).get("favorite_items", [])
        for rec in recommendations:
            rec["score"] = 10 if rec["name"] in favorites else 5

        recommendations.sort(key=lambda x: x.get("score", 0), reverse=True)

        return recommendations[:3]

    def explain_recommendation(self, item: Dict, reason: str) -> str:
        explanations = {
            "time": "Perfect for this time of day",
            "favorite": "You loved this before!",
            "budget": "Within your usual budget",
            "mood": "Comfort food for your mood",
            "popular": "Trending today!"
        }

        return explanations.get(reason, "Great choice!")

    def get_upsell_suggestions(self, main_item: str) -> List[str]:
        upsell_map = {
            "Pizza": ["Garlic Bread", "Coke", "Cheese Dip"],
            "Biryani": ["Raita", "Salad", "Gulab Jamun"],
            "Burger": ["French Fries", "Coke", "Ice Cream"],
            "Dal Chawal": ["Papad", "Pickle", "Raita"]
        }

        return upsell_map.get(main_item, [])

    async def get_shop_based_recommendations(
        self,
        shop_id: str,
        user_profile: Dict,
        context: Dict
    ) -> List[Dict]:
        """
        Get recommendations from REAL shop menu
        """
        menu_items = await prisma_connector.get_shop_menu(shop_id)

        if not menu_items:
            return self.get_time_based_recommendations()

        dietary = user_profile.get("preferences", {}).get("dietary", "none")
        if dietary == "veg":
            menu_items = [item for item in menu_items if item.get("type") == "veg"]

        budget = user_profile.get("preferences", {}).get("budget_range", "medium")
        budget_limits = {"low": 200, "medium": 400, "high": 1000}
        max_price = budget_limits.get(budget, 400)

        filtered_items = []
        for item in menu_items:
            variants = item.get("variants", [])
            for variant in variants:
                if variant.get("isAvailable") and variant.get("price", 0) <= max_price:
                    filtered_items.append({
                        "id": item.get("id"),
                        "name": item.get("name"),
                        "description": item.get("description"),
                        "category": item.get("category"),
                        "price": variant.get("price"),
                        "size": variant.get("size"),
                        "prepTime": variant.get("prepTime"),
                        "calories": item.get("calories", 0),
                        "type": item.get("type"),
                        "score": 5
                    })

        filtered_items.sort(key=lambda x: x.get("score", 0), reverse=True)
        return filtered_items[:3]


# Singleton instance
recommendation_engine = RecommendationEngine()
