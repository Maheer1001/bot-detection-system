"""The examiner: everything the captcha endpoints share, kept on the Flask app."""

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from flask.sansio.app import App

from .config import CaptchaConfig, read_config
from .decision import NextStep, PassDetails, decide_after_pass
from .generator import ChallengeGenerator, NodeGenerator
from .scoring import score_with_app_models
from .stores import ChallengeStore, TierAssignments
from .tiers import pick_variant
from .visitors import NoVisitorRecords, VisitorRecords, default_visitor_records

EXTENSION_KEY = "captcha_examiner"


@dataclass
class Examiner:
    """The examiner's configuration, state and replaceable parts."""

    config: CaptchaConfig
    generator: ChallengeGenerator
    challenges: ChallengeStore = field(default_factory=ChallengeStore)
    assignments: TierAssignments = field(default_factory=TierAssignments)
    choose_variant: Callable[[str], str] = pick_variant
    decide_after_pass: Callable[[PassDetails], NextStep] = decide_after_pass
    records: VisitorRecords = field(default_factory=NoVisitorRecords)
    score_capture: Callable[[str], None] = score_with_app_models


def create_examiner(config: CaptchaConfig | None = None, **parts: Any) -> Examiner:
    """An examiner from the configuration (the environment's by default) with any parts replaced."""
    if config is None:
        config = read_config()
    generator = parts.pop("generator", None) or NodeGenerator(config.generator_dir, config.node_command)
    records = parts.pop("records", None) or default_visitor_records()
    parts.setdefault("assignments", TierAssignments(look_up_tier=records.assigned_tier))
    return Examiner(config=config, generator=generator, records=records, **parts)


def install_examiner(app: App) -> Examiner:
    """Put an examiner on the app unless it already has one, and return the app's examiner."""
    if EXTENSION_KEY not in app.extensions:
        app.extensions[EXTENSION_KEY] = create_examiner()
    examiner: Examiner = app.extensions[EXTENSION_KEY]
    return examiner
