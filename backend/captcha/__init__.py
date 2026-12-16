"""The captcha examiner inside the Flask backend."""

from .page import page_blp
from .routes import blp

__all__ = ["blp", "page_blp"]
