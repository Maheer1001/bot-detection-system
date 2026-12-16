"""What the captcha asks the database: model tiers, the session link, and trust after a pass."""

import sys
import types

import pytest
from captcha_support import (
    GUARD_SESSION_ID,
    RIGHT_ANSWER,
    FakeClock,
    FakeGenerator,
    FakeVisitorRecords,
    back_to_captcha,
    back_to_site,
    cookie_value,
    make_app,
    make_config,
    pass_cookie_value,
    request_challenge,
    session_cookie_header,
    submit_answer,
    write_page,
)

from captcha.decision import NextStep, PassDetails, decide_after_pass
from captcha.examiner import create_examiner
from captcha.routes import stored_uri_on_site
from captcha.session_cookie import SESSION_COOKIE_NAME, new_session_id
from captcha.stores import ASSIGNMENT_TTL_SECONDS, TierAssignments
from captcha.visitors import DatabaseVisitorRecords, NoVisitorRecords, default_visitor_records

SITE = "https://guarded.example"

psycopg = pytest.importorskip("psycopg")


def app_with(tmp_path, **records):
    """A captcha app with fake visitor records built from the given values."""
    fake = FakeVisitorRecords(**records)
    return make_app(tmp_path, records=fake), fake


def continue_as_trusted(client, guard_session_id=GUARD_SESSION_ID):
    """Post the continue form for a guard session."""
    return client.post("/captcha/continue", data={"session_id": guard_session_id})


def test_the_model_tier_is_used_and_a_random_one_only_when_there_is_none():
    model_tiers = {GUARD_SESSION_ID: "hard"}
    assignments = TierAssignments(draw_tier=lambda: "easy", look_up_tier=model_tiers.get)
    assert assignments.tier_for(GUARD_SESSION_ID) == "hard"
    assert assignments.tier_for("U" * 43) == "easy"


def test_the_first_tier_is_kept_for_the_visit_even_if_the_model_scores_later():
    clock = FakeClock()
    model_tiers: dict[str, str] = {}
    assignments = TierAssignments(now=clock, draw_tier=lambda: "easy", look_up_tier=model_tiers.get)
    assert assignments.tier_for(GUARD_SESSION_ID) == "easy"
    model_tiers[GUARD_SESSION_ID] = "hard"
    assert assignments.tier_for(GUARD_SESSION_ID) == "easy"
    clock.time += ASSIGNMENT_TTL_SECONDS + 1
    assert assignments.tier_for(GUARD_SESSION_ID) == "hard"


def test_the_examiner_looks_tiers_up_in_its_records(tmp_path):
    records = FakeVisitorRecords(tiers={GUARD_SESSION_ID: "medium"})
    examiner = create_examiner(make_config(tmp_path), generator=FakeGenerator(), records=records)
    assert examiner.assignments.tier_for(GUARD_SESSION_ID) == "medium"


def test_the_assignment_endpoint_serves_the_model_tier(tmp_path):
    records = FakeVisitorRecords(tiers={GUARD_SESSION_ID: "hard"})
    assignments = TierAssignments(draw_tier=lambda: "easy", look_up_tier=records.assigned_tier)
    client = make_app(tmp_path, records=records, assignments=assignments).test_client()
    assert client.get(f"/api/captcha/assignment?session_id={GUARD_SESSION_ID}").get_json()["tier"] == "hard"


def test_without_dbhost_the_captcha_runs_without_the_database(monkeypatch):
    monkeypatch.setattr("captcha.visitors.load_dotenv", lambda: None)
    monkeypatch.delenv("DBHOST", raising=False)
    assert isinstance(default_visitor_records(), NoVisitorRecords)


def test_serving_the_page_links_a_new_captcha_session_to_the_guard_session(tmp_path):
    app, records = app_with(tmp_path)
    write_page(tmp_path / "dist")
    response = app.test_client().get(f"/?session_id={GUARD_SESSION_ID}")
    captcha_session_id = cookie_value(session_cookie_header(response))
    assert records.links == [(captcha_session_id, GUARD_SESSION_ID)]


def test_a_returning_visitor_keeps_their_captcha_session(tmp_path):
    app, records = app_with(tmp_path)
    write_page(tmp_path / "dist")
    client = app.test_client()
    existing = new_session_id()
    client.set_cookie(SESSION_COOKIE_NAME, existing)
    response = client.get(f"/?session_id={GUARD_SESSION_ID}")
    assert session_cookie_header(response) is None
    assert records.links == [(existing, GUARD_SESSION_ID)]


def test_nothing_is_linked_without_a_guard_session_id(tmp_path):
    app, records = app_with(tmp_path)
    write_page(tmp_path / "dist")
    assert app.test_client().get("/").status_code == 400
    assert records.links == []


@pytest.mark.parametrize("trust, expected", [(True, True), (False, False), (None, False)])
def test_the_assignment_says_whether_the_visit_is_trusted(tmp_path, trust, expected):
    app, _records = app_with(tmp_path, trust={GUARD_SESSION_ID: trust})
    body = app.test_client().get(f"/api/captcha/assignment?session_id={GUARD_SESSION_ID}").get_json()
    assert body == {"tier": "easy", "trusted": expected}


def test_a_trusted_visitor_continues_to_the_uri_the_guard_stored(tmp_path):
    app, records = app_with(tmp_path, trust={GUARD_SESSION_ID: True}, stored_uris={GUARD_SESSION_ID: "/shop?item=4"})
    response = continue_as_trusted(app.test_client())
    assert response.status_code == 303
    assert response.headers["Location"] == f"{SITE}/shop?item=4"
    assert records.stored_uris == {}


def test_a_trusted_visitor_with_no_stored_uri_goes_to_the_return_url(tmp_path):
    app, _records = app_with(tmp_path, trust={GUARD_SESSION_ID: True})
    assert continue_as_trusted(app.test_client()).headers["Location"] == back_to_site()


@pytest.mark.parametrize("trust", [False, None])
def test_an_untrusted_visitor_cannot_continue(tmp_path, trust):
    app, records = app_with(tmp_path, trust={GUARD_SESSION_ID: trust}, stored_uris={GUARD_SESSION_ID: "/shop"})
    response = continue_as_trusted(app.test_client())
    assert response.status_code == 303
    assert response.headers["Location"] == back_to_captcha()
    assert records.stored_uris == {GUARD_SESSION_ID: "/shop"}


def test_continue_needs_a_guard_session_id(client):
    assert continue_as_trusted(client, guard_session_id="bad id").status_code == 400


def test_a_trusted_visitor_who_passes_goes_to_the_stored_uri_with_a_pass_cookie(tmp_path):
    app, _records = app_with(tmp_path, trust={GUARD_SESSION_ID: True}, stored_uris={GUARD_SESSION_ID: "/basket"})
    client = app.test_client()
    response = submit_answer(client, request_challenge(client).get_json(), RIGHT_ANSWER)
    assert response.headers["Location"] == f"{SITE}/basket"
    assert pass_cookie_value(response) is not None


def test_an_untrusted_visitor_who_passes_gets_another_captcha(tmp_path):
    app, records = app_with(tmp_path, trust={GUARD_SESSION_ID: False}, stored_uris={GUARD_SESSION_ID: "/basket"})
    client = app.test_client()
    response = submit_answer(client, request_challenge(client).get_json(), RIGHT_ANSWER)
    assert response.headers["Location"] == back_to_captcha()
    assert pass_cookie_value(response) is None
    assert records.stored_uris == {GUARD_SESSION_ID: "/basket"}


def test_a_visit_the_model_has_not_scored_goes_back_to_the_site(tmp_path):
    app, _records = app_with(tmp_path)
    client = app.test_client()
    response = submit_answer(client, request_challenge(client).get_json(), RIGHT_ANSWER)
    assert response.headers["Location"] == back_to_site()


def test_an_unscored_visit_without_a_scanner_capture_is_not_trusted_after_a_pass(tmp_path):
    app, records = app_with(tmp_path)
    client = app.test_client()
    submit_answer(client, request_challenge(client).get_json(), RIGHT_ANSWER)
    assert records.granted == []


def test_an_unscored_visit_with_a_scanner_capture_is_trusted_until_scored(tmp_path):
    app, records = app_with(tmp_path, captures={GUARD_SESSION_ID: "capture-1"})
    client = app.test_client()
    submit_answer(client, request_challenge(client).get_json(), RIGHT_ANSWER)
    assert records.granted == [GUARD_SESSION_ID]


@pytest.mark.parametrize(
    "trusted, expected",
    [(True, NextStep.RETURN_TO_SITE), (None, NextStep.RETURN_TO_SITE), (False, NextStep.ANOTHER_CAPTCHA)],
)
def test_the_default_decision_follows_the_model(trusted, expected):
    assert decide_after_pass(PassDetails(GUARD_SESSION_ID, "easy", "maths", trusted)) is expected


@pytest.mark.parametrize(
    "stored, expected",
    [
        (None, None),
        ("", None),
        ("/a/b?c=1", f"{SITE}/a/b?c=1"),
        (f"{SITE}/a", f"{SITE}/a"),
        ("https://elsewhere.example/a", None),
        ("http://guarded.example/a", None),
        ("//elsewhere.example/a", None),
        ("javascript:alert(1)", None),
    ],
)
def test_a_stored_uri_only_leads_back_to_the_return_urls_site(stored, expected):
    assert stored_uri_on_site(f"{SITE}/_guard/resume", stored) == expected


def test_a_stored_path_stays_a_path_when_the_return_url_is_one():
    assert stored_uri_on_site("/resume", "/a") == "/a"


class FakeDb:
    """Stands in for db/db.py."""

    def __init__(self):
        """Start with no calls recorded."""
        self.calls = []

    def get_tier_for_guard_session(self, child):
        """A medium tier for G and the model's pass tier for P."""
        return {"G": "medium", "P": "pass"}.get(child)

    def create_root_session(self, root):
        """Record the call."""
        self.calls.append(("create_root_session", root))

    def link_and_verify_session_id(self, parent, child):
        """Record the call; the root is never trusted."""
        self.calls.append(("link_and_verify_session_id", parent, child))
        return False

    def get_guard_session_trust(self, child):
        """Fail as a database that is down would."""
        raise psycopg.OperationalError("database is down")

    def get_db_value(self, key, delete_now):
        """Record the call and return a stored path."""
        self.calls.append(("get_db_value", key, delete_now))
        return "/stored"


@pytest.fixture
def database(monkeypatch):
    """FakeDb in place of the db package."""
    fake = FakeDb()
    monkeypatch.setitem(sys.modules, "db", types.SimpleNamespace(db=fake))
    return fake


def test_the_database_adapter_calls_the_db_helpers(database):
    records = DatabaseVisitorRecords()
    assert records.assigned_tier("G") == "medium"
    assert records.assigned_tier("P") is None
    records.link("C", "G")
    assert records.take_stored_uri("G") == "/stored"
    assert database.calls == [
        ("create_root_session", "C"),
        ("link_and_verify_session_id", "C", "G"),
        ("get_db_value", "G", True),
    ]


def test_a_database_error_counts_as_an_unknown_visit(database):
    assert DatabaseVisitorRecords().trust("G") is None
