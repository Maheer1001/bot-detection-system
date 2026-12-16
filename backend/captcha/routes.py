"""The captcha endpoints the page calls in server mode."""

from collections.abc import Callable
from typing import Any
from urllib.parse import quote, urlsplit

from flask import Response, current_app, jsonify, redirect, request
from flask.blueprints import BlueprintSetupState
from flask_smorest import Blueprint
from werkzeug.exceptions import RequestEntityTooLarge
from werkzeug.wrappers import Response as BaseResponse

from .answers import parse_answer_field
from .checkers import is_correct
from .config import is_usable_return_url
from .decision import NextStep, PassDetails
from .examiner import EXTENSION_KEY, Examiner, install_examiner
from .generator import GeneratorError
from .guard_session import GUARD_SESSION_ID_FIELD, as_guard_session_id
from .pass_cookie import PASS_COOKIE_MAX_AGE_SECONDS, PASS_COOKIE_NAME, create_pass_cookie_value
from .stores import OpenChallenge, Verdict, VerdictStatus
from .tiers import is_tier

MAX_CHALLENGE_REQUEST_BYTES = 2 * 1024
MAX_ANSWER_FORM_BYTES = 8 * 1024
RETURN_URL_PLACEHOLDER = "{session_id}"

blp = Blueprint(
    "captcha",
    __name__,
    description="Captcha challenges: tier per guard session id, new challenges, and the answer form",
)


@blp.record_once
def _install_examiner(state: BlueprintSetupState) -> None:
    """Give the app an examiner, from the environment, when the blueprint is first registered."""
    install_examiner(state.app)


def current_examiner() -> Examiner:
    """The examiner of the running app."""
    examiner: Examiner = current_app.extensions[EXTENSION_KEY]
    return examiner


def read_guard_session_id(value: object) -> str | None:
    """The guard session id in a request field, or None when it is missing, malformed or not signed by the guard."""
    return as_guard_session_id(value, current_examiner().config.guard_session_secret)


def error_response(status: int, code: str) -> Response:
    """A JSON error with a short code."""
    response = jsonify(error=code)
    response.status_code = status
    return response


def text_response(status: int, message: str) -> Response:
    """A plain-text response."""
    return current_app.response_class(message, status=status, mimetype="text/plain")


def see_other(location: str) -> BaseResponse:
    """A 303 See Other redirect."""
    return redirect(location, code=303)


def captcha_page_for(guard_session_id: str) -> str:
    """The captcha page for a guard session id, which loads a new challenge."""
    return f"/?{GUARD_SESSION_ID_FIELD}={quote(guard_session_id, safe='')}"


def return_url_for(return_url: str, guard_session_id: str) -> str:
    """The configured return URL with the guard session id filled in."""
    return return_url.replace(RETURN_URL_PLACEHOLDER, quote(guard_session_id, safe=""))


def stored_uri_on_site(return_url: str, stored_uri: str | None) -> str | None:
    """The stored URI on the return URL's site, or None when there is none or it points elsewhere."""
    if not stored_uri or not is_usable_return_url(stored_uri):
        return None
    site = urlsplit(return_url)
    if stored_uri.startswith("/"):
        return f"{site.scheme}://{site.netloc}{stored_uri}" if site.netloc else stored_uri
    stored = urlsplit(stored_uri)
    if (stored.scheme, stored.netloc) != (site.scheme, site.netloc):
        return None
    return stored_uri


def back_to_site_url(guard_session_id: str) -> str:
    """The URI the guard stored for the visit, else the configured return URL."""
    examiner = current_examiner()
    return_url = return_url_for(examiner.config.return_url, guard_session_id)
    stored_uri = examiner.records.take_stored_uri(guard_session_id)
    url_on_site = stored_uri_on_site(return_url, stored_uri)
    if stored_uri and url_on_site is None:
        current_app.logger.warning("captcha: ignored a stored return URI that is not on the return URL's site")
    return url_on_site or return_url


@blp.after_request
def _mark_not_cacheable(response: Response) -> Response:
    """Keep every captcha response out of caches."""
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@blp.errorhandler(RequestEntityTooLarge)
def _refuse_large_body(_error: RequestEntityTooLarge) -> Response:
    """Refuse a request body over its limit."""
    return error_response(413, "bad_request")


@blp.route("/api/captcha/assignment", methods=["GET"])
def assignment() -> Response:
    """The guard session's tier and whether the visit is trusted."""
    guard_session_id = read_guard_session_id(request.args.get(GUARD_SESSION_ID_FIELD))
    if guard_session_id is None:
        return error_response(400, "session_id_required")
    examiner = current_examiner()
    tier = examiner.assignments.tier_for(guard_session_id)
    return jsonify(tier=tier, trusted=examiner.records.trust(guard_session_id) is True)


def read_challenge_request() -> dict[str, Any]:
    """The JSON object in the challenge request, or an empty one when there is none."""
    request.max_content_length = MAX_CHALLENGE_REQUEST_BYTES
    body = request.get_json(silent=True)
    return body if isinstance(body, dict) else {}


def tier_conflict(requested_tier: object, assigned_tier: str) -> str | None:
    """The 409 error code when the request names a tier other than the assigned one, else None."""
    if requested_tier is None or requested_tier == assigned_tier:
        return None
    return "tier_not_assigned" if is_tier(requested_tier) else "unknown_tier"


@blp.route("/api/captcha/challenges", methods=["POST"])
def create_challenge() -> Response:
    """A new challenge for the guard session's tier."""
    body = read_challenge_request()
    guard_session_id = read_guard_session_id(body.get(GUARD_SESSION_ID_FIELD))
    if guard_session_id is None:
        return error_response(400, "session_id_required")
    examiner = current_examiner()
    tier = examiner.assignments.tier_for(guard_session_id)
    conflict = tier_conflict(body.get("tier"), tier)
    if conflict is not None:
        return error_response(409, conflict)
    variant = examiner.choose_variant(tier)
    try:
        generated = examiner.generator.generate(variant)
    except GeneratorError as error:
        current_app.logger.error("captcha: could not generate a %s challenge: %s", variant, error)
        return error_response(503, "generator_failed")
    challenge_id = examiner.challenges.issue(guard_session_id, tier, variant, generated.solution)
    response = jsonify(challengeId=challenge_id, tier=tier, variant=variant, view=generated.view)
    response.status_code = 201
    return response


def right_answer_check(submitted_variant: str | None, answer: object) -> Callable[[OpenChallenge], bool]:
    """A check that the answer solves a challenge, and was sent for that challenge's variant."""

    def is_right_answer(challenge: OpenChallenge) -> bool:
        if challenge.variant != submitted_variant:
            return False
        return is_correct(challenge.variant, challenge.solution, answer)

    return is_right_answer


def set_pass_cookie(response: BaseResponse, guard_session_id: str, tier: str, variant: str) -> None:
    """Attach the signed pass cookie to a response."""
    secret = current_examiner().config.cookie_secret
    response.set_cookie(
        PASS_COOKIE_NAME,
        create_pass_cookie_value(secret, guard_session_id, tier, variant),
        max_age=PASS_COOKIE_MAX_AGE_SECONDS,
        path="/",
        secure=True,
        httponly=True,
        samesite="Lax",
    )


def score_visit(guard_session_id: str) -> None:
    """Score the visit's scanner capture, so the trust read next reflects how the puzzle was solved."""
    examiner = current_examiner()
    capture_id = examiner.records.capture_id(guard_session_id)
    if capture_id is not None:
        examiner.score_capture(capture_id)


def redirect_after_pass(guard_session_id: str, verdict: Verdict) -> BaseResponse:
    """Back to the site with a pass cookie, or to another captcha."""
    if verdict.tier is None or verdict.variant is None:
        raise ValueError("a passed verdict always names its challenge's tier and variant")
    examiner = current_examiner()
    score_visit(guard_session_id)
    trusted = examiner.records.trust(guard_session_id)
    next_step = examiner.decide_after_pass(PassDetails(guard_session_id, verdict.tier, verdict.variant, trusted))
    if next_step is NextStep.ANOTHER_CAPTCHA:
        return see_other(captcha_page_for(guard_session_id))
    if trusted is None and examiner.records.capture_id(guard_session_id) is not None:
        examiner.records.grant_unscored_trust(guard_session_id)
    response = see_other(back_to_site_url(guard_session_id))
    set_pass_cookie(response, guard_session_id, verdict.tier, verdict.variant)
    return response


@blp.route("/captcha/submit", methods=["POST"])
def submit_answer() -> BaseResponse:
    """Mark an answer and redirect: back to the site after a pass, else to a new challenge."""
    request.max_content_length = MAX_ANSWER_FORM_BYTES
    form = request.form
    guard_session_id = read_guard_session_id(form.get(GUARD_SESSION_ID_FIELD))
    challenge_id = form.get("challenge_id")
    if guard_session_id is None or not challenge_id:
        return text_response(400, "A guard session id and challenge id are required.")
    check = right_answer_check(form.get("variant"), parse_answer_field(form.get("answer")))
    verdict = current_examiner().challenges.answer(challenge_id, guard_session_id, check)
    if verdict.status is VerdictStatus.GUARD_SESSION_MISMATCH:
        current_app.logger.warning("captcha: refused an answer sent with a guard session id other than its challenge's")
        return text_response(403, "This challenge belongs to another visit.")
    if verdict.status is not VerdictStatus.PASSED:
        return see_other(captcha_page_for(guard_session_id))
    return redirect_after_pass(guard_session_id, verdict)


@blp.route("/captcha/continue", methods=["POST"])
def continue_trusted() -> BaseResponse:
    """Back to the site for a trusted visit, else back to the captcha page."""
    request.max_content_length = MAX_ANSWER_FORM_BYTES
    guard_session_id = read_guard_session_id(request.form.get(GUARD_SESSION_ID_FIELD))
    if guard_session_id is None:
        return text_response(400, "A guard session id is required.")
    if current_examiner().records.trust(guard_session_id) is not True:
        return see_other(captcha_page_for(guard_session_id))
    return see_other(back_to_site_url(guard_session_id))
