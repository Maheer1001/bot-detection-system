from flask_smorest import Blueprint
from flask.views import MethodView
from .schemas import EventSchema, EventAcceptedSchema, ErrorSchema, SessionSchema, ClassificationSchema
from db.db import create_capture, ingest_event, get_capture_sessions, link_capture_to_guard_session
from flask_smorest import abort
from flask import request, current_app
from datetime import datetime, timezone
from machinelearning.classifier import score_capture
from captcha.guard_session import as_guard_session_id
from uuid import uuid4
import os
import hmac

blp = Blueprint(
    "sessions",
    __name__,
    url_prefix="/sessions",
    description="Sessions management and telemetry"
)


LABEL_FIELDS = (
    "source", "author_id", "user_id", "author_type", "bot_category", "bot_name", "bot_model",
    "handedness", "age_years", "gender", "nationality", "split_origin", "automation_method", "run_id",
)


def is_data_collection_request():
    """Whether the request carries DATA_COLLECTION_SECRET in X-Data-Collection-Secret, so its labels can be kept."""
    expected = os.getenv("DATA_COLLECTION_SECRET")
    sent = request.headers.get("X-Data-Collection-Secret", "")
    return bool(expected) and hmac.compare_digest(sent, expected)


def live_capture_meta(meta):
    """The capture metadata a live visitor may set: device details only, with the labels fixed by the server."""
    device_details = {key: value for key, value in meta.items() if key not in LABEL_FIELDS}
    return {**device_details, "source": "live", "author_id": "live", "author_type": "human"}


def require_relay_secret():
    """Refuse the request unless it carries GUARD_SHARED_SECRET in X-Guard-Secret, when that secret is set."""
    expected = os.getenv("GUARD_SHARED_SECRET")
    if expected and not hmac.compare_digest(request.headers.get("X-Guard-Secret", ""), expected):
        abort(403, code="FORBIDDEN", message="Invalid guard secret.")

@blp.route("/<uuid:capture_id>/events")
class SessionEvents(MethodView):

    @blp.arguments(EventSchema)
    @blp.response(
        202,
        EventAcceptedSchema,
        description="The event was accepted for processing."
    )
    @blp.alt_response(
        400,
        schema=ErrorSchema,
        description="Request body invalid."
    )
    @blp.alt_response(
        403,
        schema=ErrorSchema,
        description="Invalid guard secret."
    )
    @blp.alt_response(
        404,
        schema=ErrorSchema,
        description="Specified session not found."
    )
    def post(self, event_data, capture_id):
        require_relay_secret()
        try:
            ingest_event(str(capture_id), event_data["event_type"], event_data["data"])
        except ValueError as e:
            abort(404, code="NOT_FOUND", message=str(e))

        return {
            "event_id": uuid4(),
            "status": "accepted",
        }


@blp.route("/<uuid:capture_id>")
class RetrieveSession(MethodView):

    @blp.response(
        200,
        SessionSchema,
        description="Current session state."
    )
    @blp.alt_response(
        404,
        schema=ErrorSchema,
        description="Specified session not found."
    )
    def get(self, capture_id):
        sessions = get_capture_sessions(str(capture_id))
        if not sessions:
            abort(404, code="NOT_FOUND", message="Specified session not found")
        else:
            first_modality = next(iter(sessions))
            _, start_epoch_ms = sessions[first_modality]

            return {
                "session_id": capture_id,
                "status": "active",
                "created_at": datetime.fromtimestamp(start_epoch_ms / 1000, tz=timezone.utc)
            }


@blp.route("/")
class StartSession(MethodView):

    @blp.response(
        201,
        SessionSchema,
        description="Session created successfully."
    )
    @blp.alt_response(
        403,
        schema=ErrorSchema,
        description="Invalid guard secret."
    )
    @blp.alt_response(
        500,
        schema=ErrorSchema,
        description="Internal server error."
    )
    def post(self):
        require_relay_secret()
        meta = request.get_json(silent=True) or {}
        capture_id = create_capture(meta if is_data_collection_request() else live_capture_meta(meta))
        guard_session_id = as_guard_session_id(meta.get("guard_session_id"), os.getenv("GUARD_SESSION_SECRET") or None)
        if guard_session_id is not None:
            link_capture_to_guard_session(capture_id, guard_session_id)
        return {
            "session_id": capture_id,
            "status": "active",
            "created_at": datetime.now(timezone.utc)
        }


@blp.route("/<uuid:capture_id>/classify")
class ClassifySession(MethodView):

    @blp.response(
        200,
        ClassificationSchema,
        description="Session classified successfully."
    )
    @blp.alt_response(
        404,
        schema=ErrorSchema,
        description="Specified session not found."
    )
    @blp.alt_response(
        403,
        schema=ErrorSchema,
        description="Invalid guard secret."
    )
    @blp.alt_response(
        503,
        schema=ErrorSchema,
        description="ML models not loaded"
    )
    def post(self, capture_id):
        require_relay_secret()

        bundle = current_app.extensions.get("ml_models")
        if bundle is None:
            abort(503, code="MODEL_UNAVAILABLE", message="ML models not loaded.")

        result = score_capture(bundle, str(capture_id))
        if result is None:
            abort(404, code="NOT_FOUND", message="Specified session not found")

        return result