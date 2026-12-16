"""The signed pass cookie and the captcha session cookie."""

import pytest
from captcha_support import (
    GUARD_SESSION_ID,
    RIGHT_ANSWER,
    SECRET,
    cookie_attributes,
    cookie_value,
    pass_cookie_value,
    request_challenge,
    session_cookie_header,
    set_cookie_header,
    submit_answer,
    write_page,
)

from captcha.pass_cookie import PASS_COOKIE_NAME, create_pass_cookie_value, verify_pass_cookie
from captcha.session_cookie import SESSION_COOKIE_MAX_AGE_SECONDS, SESSION_COOKIE_NAME, as_session_id


def test_the_pass_cookie_is_signed_and_names_the_passed_challenge(client):
    challenge = request_challenge(client).get_json()
    response = submit_answer(client, challenge, RIGHT_ANSWER)
    attributes = cookie_attributes(set_cookie_header(response, PASS_COOKIE_NAME))
    assert "HttpOnly" in attributes
    assert "SameSite=Lax" in attributes
    assert "Max-Age=600" in attributes
    payload = verify_pass_cookie(SECRET, pass_cookie_value(response))
    assert payload["guardSessionId"] == GUARD_SESSION_ID
    assert payload["tier"] == "easy"
    assert payload["variant"] == "maths"
    assert payload["expiresAt"] - payload["issuedAt"] == 600


@pytest.mark.parametrize("base_url", ["http://localhost", "https://localhost"])
def test_the_pass_cookie_is_a_host_only_secure_cookie_over_http_and_https(client, base_url):
    challenge = request_challenge(client).get_json()
    form = {"session_id": GUARD_SESSION_ID, "challenge_id": challenge["challengeId"], "variant": "maths", "answer": '{"text":"7"}'}
    response = client.post("/captcha/submit", data=form, base_url=base_url)
    attributes = cookie_attributes(set_cookie_header(response, PASS_COOKIE_NAME))
    assert PASS_COOKIE_NAME.startswith("__Host-")
    assert "Secure" in attributes
    assert "Path=/" in attributes
    assert not any(attribute.lower().startswith("domain=") for attribute in attributes)


def test_the_pass_cookie_refuses_forged_tampered_and_expired_values():
    value = create_pass_cookie_value(SECRET, GUARD_SESSION_ID, "easy", "maths", now=1_000_000)
    assert verify_pass_cookie(SECRET, value, now=1_000_000)["guardSessionId"] == GUARD_SESSION_ID
    assert verify_pass_cookie("t" * 40, value, now=1_000_000) is None
    version, payload, signature = value.split(".")
    assert verify_pass_cookie(SECRET, f"{version}.{payload}x.{signature}", now=1_000_000) is None
    assert verify_pass_cookie(SECRET, f"v2.{payload}.{signature}", now=1_000_000) is None
    assert verify_pass_cookie(SECRET, "garbage", now=1_000_000) is None
    assert verify_pass_cookie(SECRET, value, now=1_000_000 + 600) is None


def test_the_first_page_load_sets_a_host_only_session_cookie(tmp_path, client):
    write_page(tmp_path / "dist")
    header = session_cookie_header(client.get(f"/?session_id={GUARD_SESSION_ID}"))
    assert header is not None
    attributes = cookie_attributes(header)
    assert "Secure" in attributes
    assert "HttpOnly" in attributes
    assert "SameSite=Lax" in attributes
    assert "Path=/" in attributes
    assert f"Max-Age={SESSION_COOKIE_MAX_AGE_SECONDS}" in attributes
    assert not any(attribute.lower().startswith("domain=") for attribute in attributes)
    assert as_session_id(cookie_value(header)) is not None


def test_a_valid_session_cookie_is_kept_and_files_do_not_set_one(tmp_path, client):
    write_page(tmp_path / "dist")
    first = session_cookie_header(client.get(f"/?session_id={GUARD_SESSION_ID}"))
    assert first is not None
    assert session_cookie_header(client.get(f"/?session_id={GUARD_SESSION_ID}")) is None
    assert session_cookie_header(client.get(f"/some/route?session_id={GUARD_SESSION_ID}")) is None
    assert session_cookie_header(client.get("/assets/page.js")) is None
    assert client.get_cookie(SESSION_COOKIE_NAME).value == cookie_value(first)


def test_a_malformed_session_cookie_is_replaced(tmp_path, client):
    write_page(tmp_path / "dist")
    client.set_cookie(SESSION_COOKIE_NAME, "junk")
    header = session_cookie_header(client.get(f"/some/route?session_id={GUARD_SESSION_ID}"))
    assert header is not None
    value = cookie_value(header)
    assert value != "junk"
    assert as_session_id(value) == value


def test_session_ids_are_not_reused_between_visitors(tmp_path, app):
    write_page(tmp_path / "dist")
    page = f"/?session_id={GUARD_SESSION_ID}"
    values = {cookie_value(session_cookie_header(app.test_client().get(page))) for _ in range(20)}
    assert len(values) == 20
