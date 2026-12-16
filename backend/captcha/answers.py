"""Shape checks for the answer JSON a submission carries."""

import json
import math
from dataclasses import dataclass

MAX_CLICKS = 10
MAX_TEXT_LENGTH = 32


@dataclass(frozen=True)
class Point:
    """A point in picture pixels."""

    x: float
    y: float


def _refuse_non_json_constant(name: str) -> None:
    """Reject NaN and Infinity, which JSON.parse does not accept."""
    raise ValueError(f"{name} is not JSON")


def parse_answer_field(field: object) -> object | None:
    """The parsed answer form field, or None when it is missing or not valid JSON."""
    if not isinstance(field, str):
        return None
    try:
        parsed: object = json.loads(field, parse_constant=_refuse_non_json_constant)
    except ValueError:
        return None
    return parsed


def as_finite_number(value: object) -> float | None:
    """The value as a finite float, or None when it is not a finite JSON number."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        number = float(value)
    except OverflowError:
        return None
    if not math.isfinite(number):
        return None
    return number


def as_point(value: object) -> Point | None:
    """A drop point {"x", "y"}, or None when the value is not one."""
    if not isinstance(value, dict):
        return None
    x = as_finite_number(value.get("x"))
    y = as_finite_number(value.get("y"))
    if x is None or y is None:
        return None
    return Point(x, y)


def as_angle(value: object) -> float | None:
    """The angle in degrees of a rotation {"angle"}, or None when the value is not one."""
    if not isinstance(value, dict):
        return None
    return as_finite_number(value.get("angle"))


def as_clicks(value: object) -> list[Point] | None:
    """The clicks, in order, of {"clicks": [point, ...]}, or None when the value is not one."""
    if not isinstance(value, dict):
        return None
    clicks = value.get("clicks")
    if not isinstance(clicks, list) or len(clicks) > MAX_CLICKS:
        return None
    points = [as_point(click) for click in clicks]
    if any(point is None for point in points):
        return None
    return [point for point in points if point is not None]


def as_typed_text(value: object) -> str | None:
    """The text of a typed answer {"text"}, or None when the value is not one."""
    if not isinstance(value, dict):
        return None
    text = value.get("text")
    if not isinstance(text, str) or len(text) > MAX_TEXT_LENGTH:
        return None
    return text
