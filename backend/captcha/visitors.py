"""What the captcha asks the database about a visit."""

import logging
import os
from collections.abc import Callable
from typing import Protocol, TypeVar

from dotenv import load_dotenv

from .tiers import is_tier

logger = logging.getLogger(__name__)

T = TypeVar("T")


class VisitorRecords(Protocol):
    """What the captcha needs to know about a visit."""

    def assigned_tier(self, guard_session_id: str) -> str | None:
        """The tier the model assigned, or None before it has scored the visit."""
        ...

    def link(self, captcha_session_id: str, guard_session_id: str) -> None:
        """Record that the guard session belongs to this captcha session."""
        ...

    def trust(self, guard_session_id: str) -> bool | None:
        """Whether the visit is trusted, or None before the model has scored it."""
        ...

    def take_stored_uri(self, guard_session_id: str) -> str | None:
        """The URI the guard stored for this guard session, removed as it is read."""
        ...

    def capture_id(self, guard_session_id: str) -> str | None:
        """The scanner capture linked to the visit, or None before the scanner has started one."""
        ...

    def grant_unscored_trust(self, guard_session_id: str) -> None:
        """Allow an unscored visitor whose visit the scanner is capturing until the model scores them."""
        ...


class NoVisitorRecords:
    """Stands in for the database when there is none."""

    def assigned_tier(self, guard_session_id: str) -> str | None:
        """No model tier."""
        return None

    def link(self, captcha_session_id: str, guard_session_id: str) -> None:
        """Nothing to link."""

    def trust(self, guard_session_id: str) -> bool | None:
        """Never scored."""
        return None

    def take_stored_uri(self, guard_session_id: str) -> str | None:
        """No stored URI."""
        return None

    def capture_id(self, guard_session_id: str) -> str | None:
        """No capture."""
        return None

    def grant_unscored_trust(self, guard_session_id: str) -> None:
        """Nothing to update."""


class DatabaseVisitorRecords:
    """Visitor records in the team database, through db/db.py."""

    def __init__(self) -> None:
        """Import the database helpers here, since importing db.db opens a connection pool."""
        import psycopg

        from db import db

        self._db = db
        self._errors = psycopg.Error

    def _call_or_none(self, action: Callable[..., T], *args: object) -> T | None:
        """The action's result, or None after logging a database error."""
        try:
            return action(*args)
        except self._errors:
            logger.exception("captcha: database call %s failed", action.__name__)
            return None

    def assigned_tier(self, guard_session_id: str) -> str | None:
        """The model's tier from get_tier_for_guard_session."""
        tier = self._call_or_none(self._db.get_tier_for_guard_session, guard_session_id)
        return tier if is_tier(tier) else None

    def link(self, captcha_session_id: str, guard_session_id: str) -> None:
        """Create the captcha session's root row and link the guard session to it."""
        self._call_or_none(self._db.create_root_session, captcha_session_id)
        self._call_or_none(self._db.link_and_verify_session_id, captcha_session_id, guard_session_id)

    def trust(self, guard_session_id: str) -> bool | None:
        """The visit's trust from get_guard_session_trust."""
        return self._call_or_none(self._db.get_guard_session_trust, guard_session_id)

    def take_stored_uri(self, guard_session_id: str) -> str | None:
        """The guard's stored URI from get_db_value, deleted as it is read."""
        value = self._call_or_none(self._db.get_db_value, guard_session_id, True)
        return value if isinstance(value, str) and value else None

    def capture_id(self, guard_session_id: str) -> str | None:
        """The visit's capture from get_capture_for_guard_session."""
        capture_id = self._call_or_none(self._db.get_capture_for_guard_session, guard_session_id)
        return capture_id if isinstance(capture_id, str) and capture_id else None

    def grant_unscored_trust(self, guard_session_id: str) -> None:
        """Mark an unscored root session with a scanner capture trusted after a captcha pass, until it is scored."""
        self._call_or_none(self._db.grant_unscored_trust, guard_session_id)


def default_visitor_records() -> VisitorRecords:
    """The database's records when DBHOST is set, otherwise none."""
    load_dotenv()
    if not os.environ.get("DBHOST"):
        logger.warning("DBHOST is unset; the captcha runs without the database (random tiers, RETURN_URL)")
        return NoVisitorRecords()
    return DatabaseVisitorRecords()
