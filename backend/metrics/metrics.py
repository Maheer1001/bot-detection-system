from flask_smorest import Blueprint
from flask.views import MethodView

from .schemas import MetricsSummarySchema, TrafficDataPointSchema, TrafficMetricsSchema, ErrorSchema

blp = Blueprint(
    "metrics",
    __name__,
    url_prefix="/metrics",
    description="Human and bot traffic metrics."
)


@blp.route("/summary")
class MetricsSummary(MethodView):

    @blp.response(
        200, 
        MetricsSummarySchema,
        description="Metrics summary successfully retrieved."
    )
    @blp.alt_response(
        500,
        schema=ErrorSchema,
        description="Internal server error."
    )
    def get(self):
        pass


@blp.route("/traffic")
class TrafficMetrics(MethodView):

    @blp.response(
        200,
        TrafficMetricsSchema,
        description="Traffic metrics successfully retrieved"
    )
    @blp.alt_response(
        500,
        schema=ErrorSchema,
        description="Internal server error."
    )
    def get(self):
        pass