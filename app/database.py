import os
from typing import Dict, List, Optional
from datetime import datetime
import json

class DatabaseManager:
    """
    Handles database operations for AI system
    Connects to PostgreSQL via Prisma
    """
    
    def __init__(self):
        # For now, we'll use in-memory storage
        # Will connect to actual Prisma DB later
        self.profiles_cache = {}
        self.conversations_cache = {}
    
    async def save_user_profile(self, chat_id: str, profile_data: Dict):
        """Save user profile to database"""
        # Cache for now
        self.profiles_cache[chat_id] = profile_data
        return True
    
    async def load_user_profile(self, chat_id: str) -> Optional[Dict]:
        """Load user profile from database"""
        return self.profiles_cache.get(chat_id)
    
    async def save_conversation(self, chat_id: str, message: str, intent: str, role: str):
        """Save conversation message"""
        if chat_id not in self.conversations_cache:
            self.conversations_cache[chat_id] = []
        
        self.conversations_cache[chat_id].append({
            "message": message,
            "intent": intent,
            "role": role,
            "timestamp": datetime.now().isoformat()
        })
        
        return True
    
    async def get_conversation_history(self, chat_id: str, limit: int = 10) -> List[Dict]:
        """Get recent conversation history"""
        history = self.conversations_cache.get(chat_id, [])
        return history[-limit:] if history else []

# Singleton instance
db_manager = DatabaseManager()