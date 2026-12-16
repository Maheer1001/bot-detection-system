"""In-memory state of the examiner: open challenges and tier assignments."""

import threading
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from .tiers import random_tier

CHALLENGE_TTL_SECONDS = 120
MAX_ATTEMPTS = 3
ASSIGNMENT_TTL_SECONDS = 30 * 60

Clock = Callable[[], float]


class VerdictStatus(StrEnum):
    """The outcome of one answer."""

    PASSED = "passed"
    FAILED = "failed"
    EXPIRED = "expired"
    GUARD_SESSION_MISMATCH = "guard-session-mismatch"


@dataclass
class OpenChallenge:
    """A challenge waiting for answers, with its solution kept on the server."""

    guard_session_id: str
    tier: str
    variant: str
    solution: dict[str, Any]
    created_at: float
    attempts_left: int


@dataclass(frozen=True)
class Verdict:
    """The outcome of one answer, with the challenge's tier and variant."""

    status: VerdictStatus
    attempts_left: int
    tier: str | None
    variant: str | None


EXPIRED_VERDICT = Verdict(VerdictStatus.EXPIRED, attempts_left=0, tier=None, variant=None)


class ChallengeStore:
    """Open challenges and their solutions."""

    def __init__(self, now: Clock = time.monotonic) -> None:
        """Create an empty store on the given clock."""
        self._now = now
        self._lock = threading.Lock()
        self._open: dict[str, OpenChallenge] = {}

    def issue(self, guard_session_id: str, tier: str, variant: str, solution: dict[str, Any]) -> str:
        """Store a solution and return the new challenge's id."""
        with self._lock:
            moment = self._now()
            self._drop_expired(moment)
            challenge_id = str(uuid.uuid4())
            self._open[challenge_id] = OpenChallenge(guard_session_id, tier, variant, solution, moment, MAX_ATTEMPTS)
            return challenge_id

    def answer(
        self, challenge_id: str, guard_session_id: str, is_right_answer: Callable[[OpenChallenge], bool]
    ) -> Verdict:
        """Use one attempt on a challenge and return the verdict."""
        with self._lock:
            challenge = self._open.get(challenge_id)
            if challenge is None or not self._is_answerable(challenge, self._now()):
                self._open.pop(challenge_id, None)
                return EXPIRED_VERDICT
            if challenge.guard_session_id != guard_session_id:
                return Verdict(
                    VerdictStatus.GUARD_SESSION_MISMATCH, challenge.attempts_left, challenge.tier, challenge.variant
                )
            challenge.attempts_left -= 1
            passed = is_right_answer(challenge)
            if passed or challenge.attempts_left == 0:
                del self._open[challenge_id]
            if passed:
                return Verdict(VerdictStatus.PASSED, 0, challenge.tier, challenge.variant)
            return Verdict(VerdictStatus.FAILED, challenge.attempts_left, challenge.tier, challenge.variant)

    def __len__(self) -> int:
        """Number of challenges held, expired ones included until the next issue."""
        with self._lock:
            return len(self._open)

    def _drop_expired(self, moment: float) -> None:
        """Remove challenges past their lifetime."""
        expired = [key for key, challenge in self._open.items() if moment - challenge.created_at > CHALLENGE_TTL_SECONDS]
        for key in expired:
            del self._open[key]

    @staticmethod
    def _is_answerable(challenge: OpenChallenge, moment: float) -> bool:
        """Whether a challenge is within its lifetime and has attempts left."""
        return moment - challenge.created_at <= CHALLENGE_TTL_SECONDS and challenge.attempts_left > 0


def no_assigned_tier(guard_session_id: str) -> str | None:
    """No model tier: every guard session gets a random one."""
    return None


class TierAssignments:
    """The tier each guard session id was given."""

    def __init__(
        self,
        now: Clock = time.monotonic,
        draw_tier: Callable[[], str] = random_tier,
        look_up_tier: Callable[[str], str | None] = no_assigned_tier,
    ) -> None:
        """Create an empty table on the given clock, tier draw and model tier lookup."""
        self._now = now
        self._draw_tier = draw_tier
        self._look_up_tier = look_up_tier
        self._lock = threading.Lock()
        self._assignments: dict[str, tuple[str, float]] = {}

    def tier_for(self, guard_session_id: str) -> str:
        """The guard session's tier, looked up or drawn on first use; the lookup runs outside the lock."""
        with self._lock:
            existing = self._current(guard_session_id, self._now())
        if existing is not None:
            return existing
        tier = self._look_up_tier(guard_session_id) or self._draw_tier()
        with self._lock:
            moment = self._now()
            existing = self._current(guard_session_id, moment)
            if existing is not None:
                return existing
            self._assignments[guard_session_id] = (tier, moment)
            return tier

    def _current(self, guard_session_id: str, moment: float) -> str | None:
        """The guard session's stored tier, after dropping expired ones."""
        self._drop_expired(moment)
        existing = self._assignments.get(guard_session_id)
        return None if existing is None else existing[0]

    def _drop_expired(self, moment: float) -> None:
        """Remove assignments older than the guard session lifetime."""
        expired = [
            key for key, (_tier, assigned_at) in self._assignments.items() if moment - assigned_at > ASSIGNMENT_TTL_SECONDS
        ]
        for key in expired:
            del self._assignments[key]
