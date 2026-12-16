"""Fixtures shared by the captcha tests."""

import pytest
from captcha_support import make_app


@pytest.fixture
def app(tmp_path):
    """A captcha app with a fake helper, the easy tier and the maths variant."""
    return make_app(tmp_path)


@pytest.fixture
def client(app):
    """A test client of app."""
    return app.test_client()
