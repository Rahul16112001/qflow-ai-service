import json
from typing import Dict, List, Optional
from datetime import datetime
from app.config import config

class PrismaConnector:
    """
    Connects AI to your Prisma PostgreSQL database
    Fetches real menu items, user orders, shop data
    """
    
    def __init__(self):
        # We'll use HTTP to call your Express backend
        # which has Prisma already set up
        self.backend_url = config.BACKEND_URL
    
    async def get_shop_menu(self, shop_id: str) -> List[Dict]:
        """
        Get real menu items from shop
        """
        # For now, return sample data
        # We'll connect to real API in next step
        return [
            {
                "id": "1",
                "name": "Margherita Pizza",
                "description": "Classic cheese pizza",
                "category": "PIZZA",
                "variants": [
                    {"size": "Regular", "price": 250, "prepTime": 20, "isAvailable": True},
                    {"size": "Large", "price": 400, "prepTime": 25, "isAvailable": True}
                ],
                "calories": 650,
                "type": "veg"
            },
            {
                "id": "2",
                "name": "Chicken Biryani",
                "description": "Spicy chicken rice",
                "category": "RICE",
                "variants": [
                    {"size": "Half", "price": 180, "prepTime": 15, "isAvailable": True},
                    {"size": "Full", "price": 280, "prepTime": 20, "isAvailable": True}
                ],
                "calories": 550,
                "type": "non-veg"
            },
            {
                "id": "3",
                "name": "Paneer Tikka",
                "description": "Grilled cottage cheese",
                "category": "STARTERS",
                "variants": [
                    {"size": "6 pcs", "price": 160, "prepTime": 15, "isAvailable": True}
                ],
                "calories": 320,
                "type": "veg"
            }
        ]
    
    async def get_user_order_history(self, customer_id: str) -> List[Dict]:
        """
        Get user's past orders for learning
        """
        # Sample data for now
        return []
    
    async def save_ai_interaction(self, chat_id: str, interaction_data: Dict):
        """
        Save AI interaction to database
        """
        # We'll implement this to store in AIConversation table
        pass
    
    async def update_user_profile(self, chat_id: str, profile_data: Dict):
        """
        Update user profile in AIUserProfile table
        """
        # We'll implement this
        pass

# Singleton
prisma_connector = PrismaConnector()