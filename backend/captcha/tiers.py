"""The difficulty tiers and their variants, mirroring react_frontend/src/captcha/tiers.ts."""

import secrets

CAPTCHA_TIERS: dict[str, tuple[str, str]] = {
    "easy": ("jigsaw", "maths"),
    "medium": ("dragdrop", "click"),
    "hard": ("rotate", "text"),
}

TIER_IDS = tuple(CAPTCHA_TIERS)

VARIANT_IDS = tuple(variant for variants in CAPTCHA_TIERS.values() for variant in variants)


def is_tier(value: object) -> bool:
    """Whether a value names one of the tiers."""
    return isinstance(value, str) and value in CAPTCHA_TIERS


def random_tier() -> str:
    """One of the tiers, drawn at random."""
    return secrets.choice(TIER_IDS)


def pick_variant(tier: str) -> str:
    """A random variant of the tier, chosen by the server alone."""
    return secrets.choice(CAPTCHA_TIERS[tier])
