"""captcha.page: serving the built page and refusing visitors the guard did not send."""

import pytest
from captcha_support import GUARD_SESSION_ID, make_app, session_cookie_header, write_page

API_PATHS = ["/api/captcha/nope", "/api", "/sessions", "/sessions/1", "/metrics", "/swagger", "/openapi.json"]


def test_the_page_is_served_with_a_fallback_that_leaves_the_api_alone(tmp_path, client):
    write_page(tmp_path / "dist")
    root = client.get(f"/?session_id={GUARD_SESSION_ID}")
    assert root.status_code == 200
    assert b"<title>captcha</title>" in root.data
    assert root.headers["Cache-Control"] == "no-cache"
    wasm = client.get("/canvaskit.wasm")
    assert wasm.status_code == 200
    assert wasm.mimetype == "application/wasm"
    assert client.get("/assets/page.js").mimetype == "text/javascript"
    assert b"<title>captcha</title>" in client.get(f"/some/route?session_id={GUARD_SESSION_ID}").data
    for path in API_PATHS:
        response = client.get(path)
        assert response.status_code == 404, path
        assert b"<title>" not in response.data, path


def test_files_outside_the_build_are_never_served(tmp_path, client):
    write_page(tmp_path / "dist")
    (tmp_path / "secret.txt").write_text("secret", encoding="utf-8")
    assert b"secret" not in client.get("/..%2fsecret.txt").data


def test_a_missing_page_build_says_so(client):
    response = client.get("/")
    assert response.status_code == 503
    assert b"not been built" in response.data
    assert session_cookie_header(response) is None


@pytest.mark.parametrize(
    "query", ["", "?session_id=", "?session_id=short", "?session_id=bad%20id!", f"?receipt={GUARD_SESSION_ID}"]
)
def test_the_page_needs_a_guard_session_id(tmp_path, client, query):
    write_page(tmp_path / "dist")
    for path in ["/", "/some/route"]:
        response = client.get(path + query)
        assert response.status_code == 400, path + query
        assert b"website guard" in response.data
        assert b"<title>" not in response.data
        assert session_cookie_header(response) is None
    assert client.get("/assets/page.js").status_code == 200


def scanner_app(tmp_path, scanner_source=None):
    """A captcha app whose page has a body and whose scanner script holds scanner_source, if any."""
    write_page(tmp_path / "dist")
    (tmp_path / "dist" / "index.html").write_text("<!doctype html><body><div id=root></div></body>", encoding="utf-8")
    scanner = tmp_path / "scanner.js"
    if scanner_source is not None:
        scanner.write_text(scanner_source, encoding="utf-8")
    return make_app(tmp_path, config_changes={"scanner_script": scanner})


def test_the_page_carries_the_scanner_for_the_guard_session(tmp_path):
    client = scanner_app(tmp_path, 'start("__GUARD_SESSION_ID__")').test_client()
    for path in ["/", "/some/route"]:
        response = client.get(f"{path}?session_id={GUARD_SESSION_ID}")
        assert response.status_code == 200
        assert response.mimetype == "text/html"
        expected = f'<div id=root></div><script>start("{GUARD_SESSION_ID}")</script></body>'
        assert response.data.decode().endswith(expected)


def test_the_page_is_served_without_the_scanner_when_it_is_missing(tmp_path):
    response = scanner_app(tmp_path).test_client().get(f"/?session_id={GUARD_SESSION_ID}")
    assert response.status_code == 200
    assert b"<script>" not in response.data
    assert b"<div id=root></div></body>" in response.data


def test_the_repository_scanner_has_the_placeholder_the_page_fills_in():
    from captcha.config import DEFAULT_SCANNER_SCRIPT
    from captcha.page import SCANNER_SESSION_ID_PLACEHOLDER

    assert SCANNER_SESSION_ID_PLACEHOLDER in DEFAULT_SCANNER_SCRIPT.read_text(encoding="utf-8")
