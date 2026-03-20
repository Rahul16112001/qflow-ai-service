"""
Model Loader — Phase 12.

Loads intent model at startup.
Graceful fallback if model missing — never raises.
"""

import pickle
import logging
import os
from typing import Optional

from app.ai.intent_map import VALID_INTENTS

from app.config import config
MODEL_PATH = config.INTENT_MODEL_PATH

logger = logging.getLogger(__name__)

_model = None
_model_loaded = False


def load_model() -> None:
    """Load model at startup. Silent if missing."""
    global _model, _model_loaded
    if not os.path.exists(MODEL_PATH):
        logger.warning("model_loader: model not found at %s — running rules-only", MODEL_PATH)
        _model_loaded = False
        return
    try:
        with open(MODEL_PATH, "rb") as f:
            _model = pickle.load(f)
        _model_loaded = True
        logger.info("model_loader: model loaded from %s", MODEL_PATH)
    except Exception as e:
        logger.error("model_loader: failed to load model — %s", e)
        _model_loaded = False


def predict_intent(text: str) -> Optional[str]:
    """
    Predict intent from text.
    Returns valid intent string or None.
    Never raises.
    """
    if not _model_loaded or _model is None:
        return None
    try:
        prediction = _model.predict([text])[0]
        if prediction not in VALID_INTENTS:
            logger.warning("model_loader: invalid prediction=%s dropped", prediction)
            return None
        return prediction
    except Exception as e:
        logger.error("model_loader: prediction failed — %s", e)
        return None