"""Serves the built captcha page."""

import logging
from pathlib import Path, PurePosixPath

from flask import Blueprint, Response, current_app, jsonify, request, send_from_directory

from .examiner import EXTENSION_KEY, Examiner
from .guard_session import GUARD_SESSION_ID_FIELD, as_guard_session_id
from .session_cookie import SESSION_COOKIE_MAX_AGE_SECONDS, SESSION_COOKIE_NAME, as_session_id, new_session_id

API_PATH_PREFIXES = frozenset({"api", "sessions", "metrics", "swagger", "openapi.json"})

MEDIA_TYPES = {
    ".wasm": "application/wasm",
    ".js": "text/javascript",
    ".mjs": "text/javascript",
    ".css": "text/css",
    ".html": "text/html",
    ".svg": "image/svg+xml",
    ".json": "application/json",
    ".ttf": "font/ttf",
    ".woff2": "font/woff2",
}

INDEX_FILE = "index.html"
SCANNER_SESSION_ID_PLACEHOLDER = "__GUARD_SESSION_ID__"

logger = logging.getLogger(__name__)

page_blp = Blueprint("captcha_page", __name__)


def built_page_folder() -> Path:
    """The folder of the built page."""
    examiner: Examiner = current_app.extensions[EXTENSION_KEY]
    return examiner.config.frontend_dist


def text_response(status: int, message: str) -> Response:
    """A plain-text response."""
    return current_app.response_class(message, status=status, mimetype="text/plain")


def send_page_file(relative_path: str) -> Response:
    """A file from the built page, with its media type set from its extension."""
    media_type = MEDIA_TYPES.get(PurePosixPath(relative_path).suffix.lower())
    return send_from_directory(built_page_folder(), relative_path, mimetype=media_type)


def set_session_cookie(response: Response, captcha_session_id: str) -> None:
    """Give the visitor their captcha session cookie."""
    response.set_cookie(
        SESSION_COOKIE_NAME,
        captcha_session_id,
        max_age=SESSION_COOKIE_MAX_AGE_SECONDS,
        secure=True,
        httponly=True,
        samesite="Lax",
        path="/",
    )


def scanner_tag(guard_session_id: str) -> str:
    """The scanner as an inline script for the guard session, or nothing when it cannot be read."""
    examiner: Examiner = current_app.extensions[EXTENSION_KEY]
    try:
        script = examiner.config.scanner_script.read_text(encoding="utf-8")
    except OSError:
        logger.warning(
            "captcha: the scanner script %s could not be read; the page is served without it",
            examiner.config.scanner_script,
        )
        return ""
    script = script.replace(SCANNER_SESSION_ID_PLACEHOLDER, guard_session_id)
    if examiner.config.scanner_ws_url:
        script = script.replace("__SCANNER_WS_URL__", examiner.config.scanner_ws_url)
    if examiner.config.scanner_source:
        script = script.replace("__SCANNER_SOURCE__", examiner.config.scanner_source)
    return f"<script>{script}</script>"


def page_with_scanner(guard_session_id: str) -> Response:
    """The built page with the scanner added before </body>, or at the end when it has none."""
    html = (built_page_folder() / INDEX_FILE).read_text(encoding="utf-8")
    tag = scanner_tag(guard_session_id)
    body_end = html.lower().rfind("</body>")
    html = html + tag if body_end == -1 else html[:body_end] + tag + html[body_end:]
    return current_app.response_class(html, mimetype="text/html")


def send_index() -> Response:
    """The page, or a 503 when it is not built and a 400 without a guard session id."""
    if not (built_page_folder() / INDEX_FILE).is_file():
        return text_response(503, "The captcha page has not been built. See backend/README.md (captcha section).")
    examiner: Examiner = current_app.extensions[EXTENSION_KEY]
    guard_session_id = as_guard_session_id(
        request.args.get(GUARD_SESSION_ID_FIELD), examiner.config.guard_session_secret
    )
    if guard_session_id is None:
        return text_response(
            400, "This page is only reached through the website guard: the session_id is missing or malformed."
        )
    existing_session_id = as_session_id(request.cookies.get(SESSION_COOKIE_NAME))
    captcha_session_id = existing_session_id or new_session_id()
    examiner.records.link(captcha_session_id, guard_session_id)
    response = page_with_scanner(guard_session_id)
    response.headers["Cache-Control"] = "no-cache"
    if existing_session_id is None:
        set_session_cookie(response, captcha_session_id)
    return response


def belongs_to_api(path: str) -> bool:
    """Whether a path is under one of the API's prefixes."""
    first_segment = path.split("/", 1)[0]
    return first_segment in API_PATH_PREFIXES


def is_page_file(path: str) -> bool:
    """Whether a path names a file inside the built page."""
    folder = built_page_folder().resolve()
    candidate = (folder / path).resolve()
    return candidate.is_file() and candidate.is_relative_to(folder)


@page_blp.route("/", methods=["GET"])
def page_root() -> Response:
    """The captcha page."""
    return send_index()


@page_blp.route("/<path:path>", methods=["GET"])
def page_path(path: str) -> Response:
    """A file of the built page, a 404 for API paths, or the page for anything else."""
    if belongs_to_api(path):
        response = jsonify(error="not_found")
        response.status_code = 404
        return response
    if is_page_file(path):
        return send_page_file(path)
    return send_index()
