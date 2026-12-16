"""POST /captcha/submit: marking answers, the loop and where a passed visitor goes."""

import pytest
from captcha_support import (
    GUARD_SESSION_ID,
    OTHER_GUARD_SESSION_ID,
    RIGHT_ANSWER,
    RIGHT_ANSWERS,
    WRONG_ANSWER,
    FakeClock,
    back_to_captcha,
    back_to_site,
    make_app,
    pass_cookie_value,
    request_challenge,
    run_together,
    submit_answer,
)

from captcha.decision import NextStep, PassDetails, decide_after_pass
from captcha.stores import CHALLENGE_TTL_SECONDS, MAX_ATTEMPTS, ChallengeStore, TierAssignments, VerdictStatus
from captcha.tiers import CAPTCHA_TIERS, VARIANT_IDS


def test_a_wrong_answer_is_sent_back_to_the_captcha_page(client):
    challenge = request_challenge(client).get_json()
    response = submit_answer(client, challenge, WRONG_ANSWER)
    assert response.status_code == 303
    assert response.headers["Location"] == back_to_captcha()
    assert pass_cookie_value(response) is None


def test_a_correct_answer_goes_back_to_the_site_with_a_pass_cookie(client):
    challenge = request_challenge(client).get_json()
    response = submit_answer(client, challenge, {"text": " 7 "})
    assert response.status_code == 303
    assert response.headers["Location"] == back_to_site()
    assert pass_cookie_value(response) is not None


def test_the_captcha_loops_until_the_visitor_passes(client):
    """Docs/Infra.md: a failure reloads the captcha page, and this repeats until success, with no cap."""
    guard_session_id = "L" * 43
    for _ in range(25):
        challenge = request_challenge(client, guard_session_id=guard_session_id)
        assert challenge.status_code == 201
        failed = submit_answer(client, challenge.get_json(), WRONG_ANSWER, guard_session_id=guard_session_id)
        assert failed.status_code == 303
        assert failed.headers["Location"] == back_to_captcha(guard_session_id)
        assert pass_cookie_value(failed) is None
    challenge = request_challenge(client, guard_session_id=guard_session_id).get_json()
    passed = submit_answer(client, challenge, RIGHT_ANSWER, guard_session_id=guard_session_id)
    assert passed.status_code == 303
    assert passed.headers["Location"] == back_to_site(guard_session_id)
    assert pass_cookie_value(passed) is not None


def test_a_correct_answer_can_lead_to_another_captcha(tmp_path):
    asked = []

    def decide(details):
        asked.append(details)
        return NextStep.ANOTHER_CAPTCHA

    client = make_app(tmp_path, decide_after_pass=decide).test_client()
    challenge = request_challenge(client).get_json()
    response = submit_answer(client, challenge, RIGHT_ANSWER)
    assert response.status_code == 303
    assert response.headers["Location"] == back_to_captcha()
    assert pass_cookie_value(response) is None
    assert asked == [PassDetails(GUARD_SESSION_ID, "easy", "maths")]


def test_the_default_decision_returns_to_the_site():
    assert decide_after_pass(PassDetails(GUARD_SESSION_ID, "hard", "text")) is NextStep.RETURN_TO_SITE


def test_an_answer_with_another_guard_session_is_refused_without_using_an_attempt(client):
    challenge = request_challenge(client).get_json()
    for _ in range(MAX_ATTEMPTS + 1):
        refused = submit_answer(client, challenge, RIGHT_ANSWER, guard_session_id=OTHER_GUARD_SESSION_ID)
        assert refused.status_code == 403
    response = submit_answer(client, challenge, RIGHT_ANSWER)
    assert pass_cookie_value(response) is not None


def test_a_submission_needs_a_guard_session_and_challenge_id(client):
    assert client.post("/captcha/submit", data={"challenge_id": "x"}).status_code == 400
    assert client.post("/captcha/submit", data={"session_id": GUARD_SESSION_ID}).status_code == 400
    assert client.post("/captcha/submit", data={"session_id": "../x", "challenge_id": "x"}).status_code == 400


def test_an_unknown_challenge_is_sent_back(client):
    response = submit_answer(client, {"challengeId": "no-such-id", "variant": "maths"}, RIGHT_ANSWER)
    assert response.status_code == 303
    assert response.headers["Location"] == back_to_captcha()


def test_a_fourth_answer_to_the_same_challenge_is_treated_as_expired(client):
    challenge = request_challenge(client).get_json()
    for _ in range(MAX_ATTEMPTS):
        assert submit_answer(client, challenge, WRONG_ANSWER).headers["Location"] == back_to_captcha()
    late = submit_answer(client, challenge, RIGHT_ANSWER)
    assert late.headers["Location"] == back_to_captcha()
    assert pass_cookie_value(late) is None


def test_a_passed_challenge_cannot_be_replayed(client):
    challenge = request_challenge(client).get_json()
    assert pass_cookie_value(submit_answer(client, challenge, RIGHT_ANSWER)) is not None
    replay = submit_answer(client, challenge, RIGHT_ANSWER)
    assert replay.headers["Location"] == back_to_captcha()
    assert pass_cookie_value(replay) is None


def test_an_answer_naming_another_variant_is_wrong(client):
    challenge = request_challenge(client).get_json()
    response = submit_answer(client, challenge, RIGHT_ANSWER, variant="text")
    assert response.headers["Location"] == back_to_captcha()
    assert pass_cookie_value(response) is None


def test_an_answer_that_is_not_json_is_wrong(client):
    challenge = request_challenge(client).get_json()
    form = {"session_id": GUARD_SESSION_ID, "challenge_id": challenge["challengeId"], "variant": "maths", "answer": "{text: 7"}
    response = client.post("/captcha/submit", data=form)
    assert response.headers["Location"] == back_to_captcha()


def test_a_challenge_expires_after_its_lifetime(tmp_path):
    clock = FakeClock()
    client = make_app(tmp_path, challenges=ChallengeStore(now=clock)).test_client()
    late = request_challenge(client).get_json()
    clock.time += CHALLENGE_TTL_SECONDS + 1
    response = submit_answer(client, late, RIGHT_ANSWER)
    assert response.headers["Location"] == back_to_captcha()
    assert pass_cookie_value(response) is None


def test_a_challenge_is_still_answerable_at_exactly_its_lifetime(tmp_path):
    clock = FakeClock()
    client = make_app(tmp_path, challenges=ChallengeStore(now=clock)).test_client()
    challenge = request_challenge(client).get_json()
    clock.time += CHALLENGE_TTL_SECONDS
    assert pass_cookie_value(submit_answer(client, challenge, RIGHT_ANSWER)) is not None


def test_expired_challenges_are_dropped_when_a_new_one_is_issued():
    clock = FakeClock()
    store = ChallengeStore(now=clock)
    store.issue(GUARD_SESSION_ID, "easy", "maths", {"text": "7"})
    clock.time += CHALLENGE_TTL_SECONDS + 1
    store.issue(GUARD_SESSION_ID, "easy", "maths", {"text": "7"})
    assert len(store) == 1


def test_a_request_cannot_choose_where_a_passed_visitor_goes(client):
    challenge = request_challenge(client).get_json()
    form = {
        "session_id": GUARD_SESSION_ID,
        "challenge_id": challenge["challengeId"],
        "variant": "maths",
        "answer": '{"text":"7"}',
        "return_url": "https://evil.example/",
        "next": "https://evil.example/",
    }
    response = client.post("/captcha/submit?next=https://evil.example/&return_url=//evil.example", data=form)
    assert response.headers["Location"] == back_to_site()


@pytest.mark.parametrize("variant", VARIANT_IDS)
def test_every_variant_passes_through_the_endpoints(tmp_path, variant):
    tier = next(name for name, variants in CAPTCHA_TIERS.items() if variant in variants)
    client = make_app(
        tmp_path,
        assignments=TierAssignments(draw_tier=lambda: tier),
        choose_variant=lambda _: variant,
    ).test_client()
    challenge = request_challenge(client, tier=tier).get_json()
    assert challenge["variant"] == variant
    assert pass_cookie_value(submit_answer(client, challenge, WRONG_ANSWER)) is None
    challenge = request_challenge(client, tier=tier).get_json()
    assert pass_cookie_value(submit_answer(client, challenge, RIGHT_ANSWERS[variant])) is not None


def test_a_challenge_passes_only_once_when_answered_at_the_same_moment(tmp_path):
    app = make_app(tmp_path)
    challenge = request_challenge(app.test_client()).get_json()
    cookies = run_together(5, lambda _: pass_cookie_value(submit_answer(app.test_client(), challenge, RIGHT_ANSWER)))
    assert sum(cookie is not None for cookie in cookies) == 1


def test_attempts_are_counted_exactly_when_answers_arrive_together():
    store = ChallengeStore()
    challenge_id = store.issue(GUARD_SESSION_ID, "easy", "maths", {"text": "7"})
    statuses = run_together(10, lambda _: store.answer(challenge_id, GUARD_SESSION_ID, lambda challenge: False).status)
    assert statuses.count(VerdictStatus.FAILED) == MAX_ATTEMPTS
    assert statuses.count(VerdictStatus.EXPIRED) == 10 - MAX_ATTEMPTS
