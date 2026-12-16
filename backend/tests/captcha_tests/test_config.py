"""captcha.config: the settings read from environment variables."""

from pathlib import Path

import pytest
from captcha_support import SECRET

from captcha.config import DEFAULT_SCANNER_SCRIPT, is_usable_return_url, read_config


@pytest.mark.parametrize(
    "value, usable",
    [
        ("https://site.example/back", True),
        ("http://localhost:8080/", True),
        ("/resume?session_id={session_id}", True),
        ("//evil.example/", False),
        ("/\\evil.example/", False),
        ("javascript:alert(1)", False),
        ("ftp://site.example/", False),
        ("site.example", False),
        ("https://", False),
    ],
)
def test_only_http_urls_and_local_paths_are_usable_return_urls(value, usable):
    assert is_usable_return_url(value) is usable


def test_the_configuration_refuses_unsafe_values():
    with pytest.raises(ValueError):
        read_config({"RETURN_URL": "//evil.example/"})
    with pytest.raises(ValueError):
        read_config({"CAPTCHA_COOKIE_SECRET": "short"})
    config = read_config({"RETURN_URL": "/back", "CAPTCHA_COOKIE_SECRET": SECRET})
    assert (config.return_url, config.cookie_secret) == ("/back", SECRET)


def test_a_random_secret_is_used_when_none_is_configured():
    first = read_config({}).cookie_secret
    assert len(first) >= 32
    assert first != read_config({}).cookie_secret


def test_the_scanner_script_comes_from_the_repository_unless_configured():
    assert read_config({}).scanner_script == DEFAULT_SCANNER_SCRIPT
    assert read_config({"SCANNER_SCRIPT": "/srv/scanner.js"}).scanner_script == Path("/srv/scanner.js")
