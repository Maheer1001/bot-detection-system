"""Where a visitor goes after a correct answer."""

from dataclasses import dataclass
from enum import StrEnum


class NextStep(StrEnum):
    """Where a visitor who answered correctly goes next."""

    RETURN_TO_SITE = "return-to-site"
    ANOTHER_CAPTCHA = "another-captcha"


@dataclass(frozen=True)
class PassDetails:
    """The visit and the captcha that was passed."""

    guard_session_id: str
    tier: str
    variant: str
    trusted: bool | None = None


def decide_after_pass(details: PassDetails) -> NextStep:
    """Another captcha when the model says the visit is not trusted, otherwise back to the site."""
    if details.trusted is False:
        return NextStep.ANOTHER_CAPTCHA
    return NextStep.RETURN_TO_SITE
