"""
Train intent classification model.
TF-IDF + LogisticRegression.
Saves model to app/ai/models/intent_model.pkl
Run: python scripts/train_intent_model.py
"""

import json
import os
import pickle

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.metrics import accuracy_score, classification_report

DATA_PATH = "data/intent_data.json"
MODEL_PATH = "app/ai/models/intent_model.pkl"
MIN_ACCURACY = 0.90


def train():
    # Load data
    with open(DATA_PATH) as f:
        data = json.load(f)

    texts = [d["text"] for d in data]
    labels = [d["intent"] for d in data]

    # Split — 80% train, 20% held-out validation
    X_train, X_val, y_train, y_val = train_test_split(
        texts, labels, test_size=0.2, random_state=42, stratify=labels
    )

    # Pipeline — TF-IDF + LogisticRegression
    pipeline = Pipeline([
        ("tfidf", TfidfVectorizer(ngram_range=(1, 2), max_features=5000)),
        ("clf", LogisticRegression(max_iter=1000, random_state=42)),
    ])

    pipeline.fit(X_train, y_train)

    # Evaluate
    y_pred = pipeline.predict(X_val)
    accuracy = accuracy_score(y_val, y_pred)
    report = classification_report(y_val, y_pred)

    print(f"\nValidation accuracy: {accuracy:.4f}")
    print(f"\nClassification report:\n{report}")

    # Threshold check
    if accuracy < MIN_ACCURACY:
        print(f"❌ Accuracy {accuracy:.4f} below threshold {MIN_ACCURACY}.")
        print("Model NOT saved. Improve data quality before wiring.")
        return False

    # Save model
    os.makedirs(os.path.dirname(MODEL_PATH), exist_ok=True)
    with open(MODEL_PATH, "wb") as f:
        pickle.dump(pipeline, f)

    print(f"✅ Model saved to {MODEL_PATH}")
    return True


if __name__ == "__main__":
    train()