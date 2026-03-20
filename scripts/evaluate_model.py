"""
Evaluate saved intent model on held-out data.
Run independently from training.
Run: python scripts/evaluate_model.py
"""

import json
import pickle
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from sklearn.model_selection import train_test_split

DATA_PATH = "data/intent_data.json"
MODEL_PATH = "app/ai/models/intent_model.pkl"


def evaluate():
    with open(DATA_PATH) as f:
        data = json.load(f)

    texts = [d["text"] for d in data]
    labels = [d["intent"] for d in data]

    _, X_val, _, y_val = train_test_split(
        texts, labels, test_size=0.2, random_state=42, stratify=labels
    )

    with open(MODEL_PATH, "rb") as f:
        model = pickle.load(f)

    y_pred = model.predict(X_val)

    print(f"Accuracy: {accuracy_score(y_val, y_pred):.4f}")
    print(f"\nClassification Report:\n{classification_report(y_val, y_pred)}")
    print(f"\nConfusion Matrix:\n{confusion_matrix(y_val, y_pred)}")


if __name__ == "__main__":
    evaluate()