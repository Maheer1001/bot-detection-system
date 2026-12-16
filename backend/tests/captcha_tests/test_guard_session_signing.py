"""Guard session ids signed by the guard: accepted with the shared secret, refused when made up."""

import pytest
from captcha_support import GUARD_SESSION_ID, SECRET, make_app, request_challenge, write_page

from captcha.config import read_config
from captcha.guard_session import as_guard_session_id, sign_guard_session_id

GUARD_SECRET = "g" * 40
SIGNED_ID = sign_guard_session_id("0123456789abcdef0123456789abcdef", GUARD_SECRET)


def test_without_a_secret_any_id_of_the_right_shape_is_accepted():
    assert as_guard_session_id(GUARD_SESSION_ID) == GUARD_SESSION_ID
    assert as_guard_session_id(SIGNED_ID) == SIGNED_ID


def test_with_a_secret_only_ids_it_signed_are_accepted():
    assert as_guard_session_id(SIGNED_ID, GUARD_SECRET) == SIGNED_ID
    assert as_guard_session_id(GUARD_SESSION_ID, GUARD_SECRET) is None
    assert as_guard_session_id(SIGNED_ID, "h" * 40) is None
    raw_id, signature = SIGNED_ID.split("-", 1)
    assert as_guard_session_id(f"fedcba9876543210{raw_id[16:]}-{signature}", GUARD_SECRET) is None


def test_the_secret_is_read_from_the_environment_and_must_be_long():
    assert read_config({"CAPTCHA_COOKIE_SECRET": SECRET}).guard_session_secret is None
    config = read_config({"CAPTCHA_COOKIE_SECRET": SECRET, "GUARD_SESSION_SECRET": GUARD_SECRET})
    assert config.guard_session_secret == GUARD_SECRET
    with pytest.raises(ValueError):
        read_config({"GUARD_SESSION_SECRET": "short"})


@pytest.fixture
def signing_client(tmp_path):
    """A test client of a captcha app that knows the guard's secret."""
    write_page(tmp_path / "dist")
    return make_app(tmp_path, config_changes={"guard_session_secret": GUARD_SECRET}).test_client()


def test_the_page_needs_a_guard_signed_id(signing_client):
    assert signing_client.get(f"/?session_id={GUARD_SESSION_ID}").status_code == 400
    assert signing_client.get(f"/?session_id={SIGNED_ID}").status_code == 200


def test_the_endpoints_need_a_guard_signed_id(signing_client):
    assert request_challenge(signing_client, guard_session_id=GUARD_SESSION_ID).status_code == 400
    assert request_challenge(signing_client, guard_session_id=SIGNED_ID).status_code == 201
    assert signing_client.get(f"/api/captcha/assignment?session_id={GUARD_SESSION_ID}").status_code == 400
    assert signing_client.get(f"/api/captcha/assignment?session_id={SIGNED_ID}").status_code == 200
    made_up = {"session_id": GUARD_SESSION_ID, "challenge_id": "x", "variant": "maths", "answer": "{}"}
    assert signing_client.post("/captcha/submit", data=made_up).status_code == 400
    assert signing_client.post("/captcha/continue", data={"session_id": GUARD_SESSION_ID}).status_code == 400
