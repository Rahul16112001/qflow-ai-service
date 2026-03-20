import random
from typing import Dict, List

class ResponseGenerator:
    """
    Generates natural, context-aware responses
    Adapts tone based on: user relationship, mood, time
    """
    
    def __init__(self):
        # Response templates
        self.greetings = {
            "morning": ["Good morning!", "Subah ho gayi! ☀️", "Morning! Ready for breakfast?"],
            "afternoon": ["Hey there! 😊", "Good afternoon!", "Kya haal hai?"],
            "evening": ["Good evening!", "Shaam ho gayi! 🌆", "Evening! Hungry?"],
            "night": ["Hey! Late night cravings? 🌙", "Still awake? 😄", "Late night order?"]
        }
        
        self.acknowledgments = {
            "order": [
                "Sure! I can help you order.",
                "Perfect! Let's get you some food.",
                "Great choice! Let me help.",
                "Bilkul! Order lagata hoon."
            ],
            "menu": [
                "Let me show you our menu!",
                "Here's what we have today!",
                "Check out these options!",
                "Menu dekho:"
            ],
            "recommend": [
                "I've got some great suggestions!",
                "Based on what I know about you...",
                "Let me recommend something!",
                "Mere paas accha suggestion hai!"
            ]
        }
        
        self.mood_responses = {
            "stressed": [
                "Looks like you need some comfort food! 🍕",
                "Tough day? Let me cheer you up with food!",
                "Stress-buster food coming up!"
            ],
            "happy": [
                "Great mood! Let's celebrate with good food! 🎉",
                "Happy vibes! Time for something special!",
                "Khushi ka mauka! Special order?"
            ],
            "hungry": [
                "Super hungry? I'll suggest something filling!",
                "Bhook lagi hai! Quick and tasty options coming up!",
                "Let's fix that hunger fast! 🍔"
            ]
        }
    
    def generate_greeting(self, user_profile: Dict, context: Dict) -> str:
        """Generate personalized greeting"""
        from datetime import datetime
        hour = datetime.now().hour
        
        # Determine time of day
        if 5 <= hour < 12:
            time_key = "morning"
        elif 12 <= hour < 17:
            time_key = "afternoon"
        elif 17 <= hour < 21:
            time_key = "evening"
        else:
            time_key = "night"
        
        greeting = random.choice(self.greetings[time_key])
        
        # Add personalization for regular customers
        total_orders = user_profile.get("total_orders", 0)
        if total_orders >= 10:
            greeting += " Welcome back! 😊"
        
        return greeting
    
    def generate_response(
        self, 
        intent: str, 
        user_profile: Dict, 
        context: Dict,
        entities: Dict
    ) -> str:
        """Generate complete response"""
        
        # Start with acknowledgment
        if intent in self.acknowledgments:
            response = random.choice(self.acknowledgments[intent])
        else:
            response = "I understand."
        
        # Add mood-based touch
        mood = context.get("user_mood", "neutral")
        if mood in self.mood_responses and random.random() > 0.5:
            response += " " + random.choice(self.mood_responses[mood])
        
        # Add entity-specific information
        items = entities.get("items", [])
        if items and intent == "ORDER":
            response += f" You mentioned: {', '.join(items)}."
        
        return response
    
    def generate_recommendation_text(
        self, 
        items: List[Dict], 
        reason: str,
        user_profile: Dict
    ) -> str:
        """Generate recommendation explanation"""
        
        total_orders = user_profile.get("total_orders", 0)
        
        # Personalized intro
        if total_orders >= 5:
            intro = "Based on your preferences, I recommend:"
        else:
            intro = "Here's what's popular today:"
        
        # Build recommendation list
        recommendations = []
        for idx, item in enumerate(items[:3], 1):
            name = item.get("name", "Item")
            price = item.get("price", 0)
            recommendations.append(f"{idx}. {name} - ₹{price}")
        
        response = f"{intro}\n\n" + "\n".join(recommendations)
        
        return response
    
    def generate_upsell_text(self, main_item: str, extras: List[str]) -> str:
        """Generate upsell suggestion"""
        
        templates = [
            f"Want to add something with {main_item}?",
            f"People usually order these with {main_item}:",
            f"Complete your meal! Add:",
            f"{main_item} ke saath ye bhi try karo:"
        ]
        
        intro = random.choice(templates)
        items_list = ", ".join(extras)
        
        return f"{intro}\n{items_list}"
    
    def generate_error_message(self, error_type: str) -> str:
        """Generate friendly error messages"""
        
        errors = {
            "no_menu": "Oops! Menu not available right now. Try again in a moment!",
            "out_of_stock": "Sorry, that item is sold out today. 😔 Can I suggest something else?",
            "service_down": "Having technical issues. Our team is fixing it! Try again soon.",
            "unclear": "I didn't quite understand. Can you rephrase that? 🤔"
        }
        
        return errors.get(error_type, "Something went wrong. Please try again!")
    
    def add_emoji(self, text: str, mood: str) -> str:
        """Add appropriate emoji based on mood"""
        
        emoji_map = {
            "happy": " 😊",
            "stressed": " 💪",
            "hungry": " 🍕",
            "neutral": " 👍"
        }
        
        return text + emoji_map.get(mood, "")

# Singleton instance
response_generator = ResponseGenerator()