from marshmallow import Schema, fields


class KvSetSchema(Schema):
    key = fields.String(required=True)
    value = fields.String(required=True)
    expires_at = fields.Integer(required=True)


class KvGetQuerySchema(Schema):
    key = fields.String(required=True)
    delete_now = fields.Boolean(load_default=False)


class KvValueResponseSchema(Schema):
    value = fields.String(allow_none=True, required=True)


class RootSessionValidResponseSchema(Schema):
    is_trusted = fields.Boolean(required=True)


class ChildSessionValidResponseSchema(Schema):
    is_trusted = fields.Boolean(required=True)
    is_temp = fields.Boolean(required=True)


class LinkSessionSchema(Schema):
    parent_session_id = fields.String(required=True)
    child_session_id = fields.String(required=True)


class TemporalSessionUpdateSchema(Schema):
    temp_session_id = fields.String(required=True)
    new_session_id = fields.String(required=True)


class StatusResponseSchema(Schema):
    status = fields.String(required=True)
