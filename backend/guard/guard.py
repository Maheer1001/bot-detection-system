from flask.views import MethodView
from flask_smorest import Blueprint

from db.db import (
    get_child_session_id_valid,
    get_db_value,
    get_root_session_id_valid,
    link_and_verify_session_id,
    set_db_value,
    update_temporal_session_id,
)
from .schemas import (
    ChildSessionValidResponseSchema,
    KvGetQuerySchema,
    KvSetSchema,
    KvValueResponseSchema,
    LinkSessionSchema,
    RootSessionValidResponseSchema,
    StatusResponseSchema,
    TemporalSessionUpdateSchema,
)

blp = Blueprint(
    "guard",
    __name__,
    url_prefix="/guard",
    description="Guard session and key-value helpers",
)


@blp.route("/kv")
class KvStore(MethodView):

    @blp.arguments(KvGetQuerySchema, location="query")
    @blp.response(
        200,
        KvValueResponseSchema,
        description="Value retrieved from kvstore.",
    )
    def get(self, query_args):
        value = get_db_value(query_args["key"], query_args["delete_now"])
        return {"value": value}

    @blp.arguments(KvSetSchema)
    @blp.response(
        200,
        StatusResponseSchema,
        description="Value stored in kvstore.",
    )
    def put(self, payload):
        set_db_value(payload["key"], payload["value"], payload["expires_at"])
        return {"status": "ok"}


@blp.route("/root-sessions/<string:root_session_id>/valid")
class RootSessionValid(MethodView):

    @blp.response(
        200,
        RootSessionValidResponseSchema,
        description="Root session trust status.",
    )
    def get(self, root_session_id):
        is_trusted = get_root_session_id_valid(root_session_id)
        return {"is_trusted": is_trusted}


@blp.route("/child-sessions/<string:child_session_id>/valid")
class ChildSessionValid(MethodView):

    @blp.response(
        200,
        ChildSessionValidResponseSchema,
        description="Child session trust and temporal status.",
    )
    def get(self, child_session_id):
        is_trusted, is_temp = get_child_session_id_valid(child_session_id)
        return {"is_trusted": is_trusted, "is_temp": is_temp}


@blp.route("/sessions/link")
class LinkSession(MethodView):

    @blp.arguments(LinkSessionSchema)
    @blp.response(
        200,
        RootSessionValidResponseSchema,
        description="Child session linked to parent root session.",
    )
    def post(self, payload):
        is_trusted = link_and_verify_session_id(
            payload["parent_session_id"],
            payload["child_session_id"],
        )
        return {"is_trusted": is_trusted}


@blp.route("/sessions/temporal")
class TemporalSession(MethodView):

    @blp.arguments(TemporalSessionUpdateSchema)
    @blp.response(
        200,
        StatusResponseSchema,
        description="Temporal session ID updated.",
    )
    def put(self, payload):
        update_temporal_session_id(
            payload["temp_session_id"],
            payload["new_session_id"],
        )
        return {"status": "ok"}
