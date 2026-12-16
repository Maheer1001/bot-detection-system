from marshmallow import Schema, fields


class MetricsSummarySchema(Schema):
    total_sessions = fields.Integer(required=True)
    total_classifications = fields.Integer(required=True)

    human_traffic = fields.Integer(required=True)
    bot_traffic = fields.Integer(required=True)
    ai_traffic = fields.Integer(required=True)


class TrafficDataPointSchema(Schema):
    timestamp = fields.DateTime(required=True)

    human = fields.Integer(required=True)
    bot = fields.Integer(required=True)


class TrafficMetricsSchema(Schema):
    interval = fields.String(required=True)

    data = fields.List(
        fields.Nested(TrafficDataPointSchema),
        required=True
    )


class ErrorSchema(Schema):
    code = fields.String(required=True)
    message = fields.String(required=True)