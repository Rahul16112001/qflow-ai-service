"""
Generate synthetic intent classification dataset.
200 examples per intent × 4 intents = 800 total.
Output: data/intent_data.json
Run: python scripts/generate_synthetic_data.py
"""

import json
import random
import os

TEMPLATES = {
    "start_task": [
        "i want to order {domain}",
        "i need {domain}",
        "get me {domain}",
        "i'd like to order {domain}",
        "can i get {domain}",
        "i want {domain}",
        "order {domain} for me",
        "start a {domain} order",
        "begin {domain} order",
        "buy {domain}",
        "i want to buy {domain}",
        "let's order {domain}",
        "place a {domain} order",
        "i need to get {domain}",
        "help me order {domain}",
        "i'm looking for {domain}",
        "find me some {domain}",
        "i want to get {domain}",
        "can you get me {domain}",
        "order some {domain}",
    ],
    "confirm": [
        "yes",
        "yeah",
        "yep",
        "ok",
        "okay",
        "sure",
        "confirm",
        "confirmed",
        "that's correct",
        "that is correct",
        "yes please",
        "absolutely",
        "sounds good",
        "perfect",
        "go ahead",
        "proceed",
        "yes that's right",
        "correct",
        "affirmative",
        "i confirm",
    ],
    "cancel": [
        "no",
        "cancel",
        "stop",
        "abort",
        "quit",
        "nope",
        "never mind",
        "forget it",
        "cancel that",
        "stop the order",
        "i changed my mind",
        "don't proceed",
        "cancel the order",
        "abort the order",
        "no thanks",
        "i don't want it",
        "stop that",
        "quit it",
        "let's stop",
        "i want to cancel",
    ],
    "provide_info": [
        "my name is {name}",
        "it's {name}",
        "the address is {address}",
        "i live at {address}",
        "my phone is {phone}",
        "size {size}",
        "i want size {size}",
        "in {color}",
        "the color is {color}",
        "i prefer {color}",
        "delivery please",
        "pickup",
        "i'll pick it up",
        "deliver to my address",
        "cash on delivery",
        "pay online",
        "as soon as possible",
        "for tomorrow",
        "extra large",
        "medium size",
    ],
}

DOMAINS = ["food", "shoes"]
NAMES = ["john", "sarah", "mike", "emma", "alex"]
ADDRESSES = ["123 main st", "45 oak ave", "7 elm road"]
PHONES = ["555-1234", "555-5678", "555-9012"]
SIZES = ["6", "7", "8", "9", "10", "11"]
COLORS = ["black", "white", "red", "blue"]

TARGET_PER_INTENT = 200


def fill_template(template: str) -> str:
    return template.format(
        domain=random.choice(DOMAINS),
        name=random.choice(NAMES),
        address=random.choice(ADDRESSES),
        phone=random.choice(PHONES),
        size=random.choice(SIZES),
        color=random.choice(COLORS),
    )


def generate():
    examples = []
    for intent, templates in TEMPLATES.items():
        count = 0
        while count < TARGET_PER_INTENT:
            template = random.choice(templates)
            text = fill_template(template)
            examples.append({"text": text, "intent": intent})
            count += 1

    random.shuffle(examples)

    os.makedirs("data", exist_ok=True)
    with open("data/intent_data.json", "w") as f:
        json.dump(examples, f, indent=2)

    print(f"Generated {len(examples)} examples")
    for intent in TEMPLATES:
        count = sum(1 for e in examples if e["intent"] == intent)
        print(f"  {intent}: {count}")


if __name__ == "__main__":
    generate()