"""Scoring a visit's scanner capture with the app's bot detection models."""

import logging

from flask import current_app

logger = logging.getLogger(__name__)

MODELS_EXTENSION_KEY = "ml_models"


def score_with_app_models(capture_id: str) -> None:
    """Score the capture and store its trust, or do nothing when the models are not loaded."""
    models = current_app.extensions.get(MODELS_EXTENSION_KEY)
    if models is None:
        logger.warning("captcha: the bot detection models are not loaded, so capture %s was not scored", capture_id)
        return
    from machinelearning.classifier import score_capture

    try:
        score_capture(models, capture_id)
    except Exception:
        logger.exception("captcha: scoring capture %s failed", capture_id)
