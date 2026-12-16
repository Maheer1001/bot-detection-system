"""Tier assignment and issuing challenges."""

import json

from captcha_support import (
    GUARD_SESSION_ID,
    FailingGenerator,
    FakeClock,
    FakeGenerator,
    make_app,
    request_challenge,
)

from captcha.stores import TierAssignments
from captcha.tiers import CAPTCHA_TIERS, pick_variant


def test_tiers_group_the_variants():
    assert CAPTCHA_TIERS == {
        "easy": ("jigsaw", "maths"),
        "medium": ("dragdrop", "click"),
        "hard": ("rotate", "text"),
    }


def test_assignment_needs_a_guard_session_and_keeps_the_tier(tmp_path):
    client = make_app(tmp_path, assignments=TierAssignments()).test_client()
    assert client.get("/api/captcha/assignment").status_code == 400
    assert client.get("/api/captcha/assignment?session_id=short").get_json() == {"error": "session_id_required"}
    first = client.get(f"/api/captcha/assignment?session_id={GUARD_SESSION_ID}")
    assert first.status_code == 200
    assert first.headers["Cache-Control"] == "no-store"
    tier = first.get_json()["tier"]
    assert tier in CAPTCHA_TIERS
    for _ in range(20):
        assert client.get(f"/api/captcha/assignment?session_id={GUARD_SESSION_ID}").get_json()["tier"] == tier


def test_tier_assignment_is_drawn_again_after_the_guard_session_lifetime():
    clock = FakeClock()
    draws = iter(["easy", "hard"])
    assignments = TierAssignments(now=clock, draw_tier=lambda: next(draws))
    assert assignments.tier_for(GUARD_SESSION_ID) == "easy"
    clock.time += 30 * 60 - 1
    assert assignments.tier_for(GUARD_SESSION_ID) == "easy"
    clock.time += 2
    assert assignments.tier_for(GUARD_SESSION_ID) == "hard"


def test_a_challenge_needs_a_guard_session(client):
    assert client.post("/api/captcha/challenges", json={"tier": "easy"}).status_code == 400
    assert client.post("/api/captcha/challenges", data="not json", content_type="application/json").status_code == 400
    refused = request_challenge(client, guard_session_id="bad id!")
    assert refused.get_json() == {"error": "session_id_required"}


def test_a_challenge_for_another_tier_is_refused(client):
    refused = request_challenge(client, tier="hard")
    assert refused.status_code == 409
    assert refused.get_json() == {"error": "tier_not_assigned"}
    assert request_challenge(client, tier="impossible").get_json() == {"error": "unknown_tier"}
    assert request_challenge(client, tier="easy").status_code == 201
    assert request_challenge(client, tier=None).status_code == 201


def test_a_challenge_carries_the_view_but_never_the_solution(client):
    response = request_challenge(client, tier="easy")
    assert response.status_code == 201
    assert response.headers["Cache-Control"] == "no-store"
    body = response.get_json()
    assert set(body) == {"challengeId", "tier", "variant", "view"}
    assert body["tier"] == "easy"
    assert body["variant"] == "maths"
    assert "solution" not in json.dumps(body)


def test_the_server_picks_the_variant_and_ignores_the_hints(tmp_path):
    asked = []

    def choose(tier):
        asked.append(tier)
        return "jigsaw"

    client = make_app(tmp_path, choose_variant=choose).test_client()
    response = request_challenge(client, tier="easy", keep_variant="maths", avoid_variant="jigsaw")
    assert response.get_json()["variant"] == "jigsaw"
    assert asked == ["easy"]


def test_the_default_variant_choice_stays_in_the_tier_whatever_the_hints(tmp_path):
    generator = FakeGenerator()
    client = make_app(
        tmp_path,
        generator=generator,
        choose_variant=pick_variant,
        assignments=TierAssignments(draw_tier=lambda: "medium"),
    ).test_client()
    for _ in range(40):
        response = request_challenge(client, tier="medium", keep_variant="maths", avoid_variant="click")
        assert response.get_json()["variant"] in CAPTCHA_TIERS["medium"]
    assert set(generator.variants) == set(CAPTCHA_TIERS["medium"])


def test_the_helper_failing_gives_503(tmp_path):
    client = make_app(tmp_path, generator=FailingGenerator()).test_client()
    response = request_challenge(client)
    assert response.status_code == 503
    assert response.get_json() == {"error": "generator_failed"}


def test_an_oversized_challenge_request_is_refused(client):
    response = client.post("/api/captcha/challenges", json={"session_id": GUARD_SESSION_ID, "padding": "x" * 5000})
    assert response.status_code == 413
