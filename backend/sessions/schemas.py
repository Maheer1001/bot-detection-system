from marshmallow import Schema, fields


class EventSchema(Schema):
    event_type = fields.String(
        required=True,
        metadata={
            "description": "The type of browser or interaction event."
        },
    )

    timestamp = fields.DateTime(
        required=True,
        metadata={
            "description": "The time at which the event occurred."
        },
    )

    fingerprint = fields.Dict(
        keys=fields.String(),
        values=fields.Raw(),
        required=False,
        metadata={
            "description": (
                "Flexible browser fingerprint attributes associated "
                "with the event."
            )
        },
    )

    data = fields.Dict(
        keys=fields.String(),
        values=fields.Raw(),
        required=True,
        metadata={
            "description": "Event-specific data."
        },
    )


class EventAcceptedSchema(Schema):
    event_id = fields.UUID(
        required=True,
        metadata={
            "description": "Unique identifier assigned to the accepted event."
        },
    )

    status = fields.String(
        required=True,
        metadata={
            "description": "Event acceptance status."
        }
    )


class SessionSchema(Schema):
    session_id = fields.UUID(required=True)

    status = fields.String(
        required=True,
        metadata={
            "description": "Current status of the session"
        }
    )

    created_at = fields.DateTime(required=True)

    fingerprint = fields.Dict(
        keys=fields.String(),
        values=fields.Raw(),
        required=False
    )


class ClassificationSchema(Schema):
    classification = fields.String(required=True)
    confidence = fields.Float(required=True)
    p_human = fields.Float(required=True)
    p_mouse = fields.Float(allow_none=True)
    p_keystroke = fields.Float(allow_none=True)
    recommended_tier = fields.String(required=True)


class ErrorSchema(Schema):
    code = fields.String(required=True)
    message = fields.String(required=True)