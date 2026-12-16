import json
from pathlib import Path
import numpy as np
import torch

from db.db import get_capture_events, update_root_trust
from .train import (
    BotDetector1DCNN,
    apply_scaler,
    encode_keystroke_events,
    encode_mouse_events,
)

DEFAULT_ARTIFACTS_DIRECTORY = Path(__file__).resolve().parent / "artifacts"


# map CNN score to captcha difficulties
def tier_for_score(p_human):
    if p_human >= 0.75:
        return "pass"
    if p_human >= 0.55:
        return "easy"
    if p_human >= 0.30:
        return "medium"

    return "hard"


# container to hold the two CNNs (mouse and keystroke).
# holds the two models in self.models loaded onto CPU.
class ModelBundle:
    def __init__(self, artifacts_directory):
        with open(artifacts_directory / "scalers.json", "r") as file:
            self.scalers = json.load(file)

        self.models = {}
        for name in ("mouse", "keystroke"):
            config = self.scalers[name]
            model = BotDetector1DCNN(in_channels=config["in_channels"])
            state = torch.load(artifacts_directory / f"{name}.pt", map_location="cpu", weights_only=True)
            model.load_state_dict(state)
            model.eval()
            self.models[name] = model

    def score_windows(self, modality, X, mask):
        if len(X) == 0:
            return None

        config = self.scalers[modality]
        X_scaled = apply_scaler(X, mask, config["means"], config["stds"], config["cont_idx"])
        with torch.no_grad():
            logits = self.models[modality](
                torch.from_numpy(X_scaled),
                torch.from_numpy(mask)
            )
            return float(logits.mean())


def load_models(artifacts_directory):
    return ModelBundle(artifacts_directory or DEFAULT_ARTIFACTS_DIRECTORY)


# below function asks the two models for mouse and keystroke logit (pre-squished score value)
# averaging the logits before sigmoid (squashing them down to bounded score) means a high-confidence human score
# from one model is not unfairly outweighed by an unsure ~0.5 score from the other model.
def score_capture(model_bundle, capture_id):
    events = get_capture_events(capture_id)
    if events is None:
        return None
    mouse_rows, key_segments = events

    mouse_config = model_bundle.scalers["mouse"]
    keystroke_config = model_bundle.scalers["keystroke"]
    mouse_windows, mouse_mask = encode_mouse_events(mouse_rows, mouse_config["window_size"], mouse_config["stride"])
    keystroke_windows, keystroke_mask = encode_keystroke_events(key_segments, keystroke_config["window_size"], keystroke_config["stride"])

    mouse_logit = model_bundle.score_windows("mouse", mouse_windows, mouse_mask)
    keystroke_logit = model_bundle.score_windows("keystroke", keystroke_windows, keystroke_mask)

    logits = [ logit for logit in (mouse_logit, keystroke_logit) if logit is not None ]
    if not logits:
        return {
            "classification": "unknown",
            "confidence": 0.5,
            "p_human": 0.5,
            "p_mouse": None,
            "p_keystroke": None,
            "recommended_tier": "easy"
        }

    fused_logit = sum(logits) / len(logits)
    p_human = float(torch.sigmoid(torch.tensor(fused_logit)))
    p_mouse = float(torch.sigmoid(torch.tensor(mouse_logit))) if mouse_logit is not None else None
    p_keystroke = float(torch.sigmoid(torch.tensor(keystroke_logit))) if keystroke_logit is not None else None
    tier = tier_for_score(p_human)

    update_root_trust(capture_id, p_human, tier, p_human >= 0.75)
    return {
        "classification": "human" if p_human >= 0.5 else "bot",
        "confidence": p_human,
        "p_human": p_human,
        "p_mouse": p_mouse,
        "p_keystroke": p_keystroke,
        "recommended_tier": tier
    }