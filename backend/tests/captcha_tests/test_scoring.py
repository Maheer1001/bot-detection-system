"""Scoring the visit's scanner capture when a captcha answer is right."""

import sys
import types

import pytest
from captcha_support import (
    GUARD_SESSION_ID,
    RIGHT_ANSWER,
    WRONG_ANSWER,
    FakeVisitorRecords,
    back_to_captcha,
    back_to_site,
    make_app,
    request_challenge,
    submit_answer,
)
from flask import Flask

from captcha.scoring import MODELS_EXTENSION_KEY, score_with_app_models
from captcha.visitors import DatabaseVisitorRecords, NoVisitorRecords

CAPTURE_ID = "5b0f6c3e-2a4d-4a8e-9a51-3c1f2b7d9e10"


def scoring_client(tmp_path, captures=None, score=None):
    """A test client whose records hold the captures and whose scorer is score, with the records."""
    records = FakeVisitorRecords(captures=captures)
    scored = []

    def score_capture(capture_id):
        scored.append(capture_id)
        if score is not None:
            score(records)

    app = make_app(tmp_path, records=records, score_capture=score_capture)
    return app.test_client(), scored


def test_a_right_answer_scores_the_capture_before_trust_is_read(tmp_path):
    def found_a_bot(records):
        records.trusts[GUARD_SESSION_ID] = False

    client, scored = scoring_client(tmp_path, {GUARD_SESSION_ID: CAPTURE_ID}, found_a_bot)
    response = submit_answer(client, request_challenge(client).get_json(), RIGHT_ANSWER)
    assert scored == [CAPTURE_ID]
    assert response.headers["Location"] == back_to_captcha()


def test_a_human_score_sends_the_visitor_back_to_the_site(tmp_path):
    def found_a_human(records):
        records.trusts[GUARD_SESSION_ID] = True

    client, scored = scoring_client(tmp_path, {GUARD_SESSION_ID: CAPTURE_ID}, found_a_human)
    response = submit_answer(client, request_challenge(client).get_json(), RIGHT_ANSWER)
    assert scored == [CAPTURE_ID]
    assert response.headers["Location"] == back_to_site()


def test_a_visit_without_a_capture_is_not_scored(tmp_path):
    client, scored = scoring_client(tmp_path)
    response = submit_answer(client, request_challenge(client).get_json(), RIGHT_ANSWER)
    assert scored == []
    assert response.headers["Location"] == back_to_site()


def test_a_wrong_answer_is_not_scored(tmp_path):
    client, scored = scoring_client(tmp_path, {GUARD_SESSION_ID: CAPTURE_ID})
    submit_answer(client, request_challenge(client).get_json(), WRONG_ANSWER)
    assert scored == []


def test_no_capture_is_known_without_the_database():
    assert NoVisitorRecords().capture_id(GUARD_SESSION_ID) is None


@pytest.mark.parametrize("stored, expected", [(CAPTURE_ID, CAPTURE_ID), (None, None), ("", None)])
def test_the_database_adapter_reads_the_visits_capture(monkeypatch, stored, expected):
    pytest.importorskip("psycopg")
    asked = []

    def get_capture_for_guard_session(guard_session_id):
        asked.append(guard_session_id)
        return stored

    fake_db = types.SimpleNamespace(get_capture_for_guard_session=get_capture_for_guard_session)
    monkeypatch.setitem(sys.modules, "db", types.SimpleNamespace(db=fake_db))
    assert DatabaseVisitorRecords().capture_id(GUARD_SESSION_ID) == expected
    assert asked == [GUARD_SESSION_ID]


@pytest.fixture
def classifier(monkeypatch):
    """A stand-in machinelearning.classifier that records what it scores."""
    scored = []
    module = types.SimpleNamespace(score_capture=lambda models, capture_id: scored.append((models, capture_id)))
    monkeypatch.setitem(sys.modules, "machinelearning.classifier", module)
    return module, scored


def test_the_app_models_score_the_capture(classifier):
    _module, scored = classifier
    app = Flask(__name__)
    app.extensions[MODELS_EXTENSION_KEY] = "models"
    with app.app_context():
        score_with_app_models(CAPTURE_ID)
    assert scored == [("models", CAPTURE_ID)]


def test_nothing_is_scored_without_loaded_models(classifier):
    _module, scored = classifier
    with Flask(__name__).app_context():
        score_with_app_models(CAPTURE_ID)
    assert scored == []


def test_a_scoring_failure_is_logged_and_not_raised(classifier, caplog):
    module, _scored = classifier

    def fail(models, capture_id):
        raise RuntimeError("database is down")

    module.score_capture = fail
    app = Flask(__name__)
    app.extensions[MODELS_EXTENSION_KEY] = "models"
    with app.app_context():
        score_with_app_models(CAPTURE_ID)
    assert "scoring capture" in caplog.text
