"""Answer checks for each captcha variant."""

import math
from collections.abc import Callable
from typing import Any, TypedDict

from .answers import Point, as_angle, as_clicks, as_point, as_typed_text

JIGSAW_TOLERANCE_PX = 5
DRAGDROP_TOLERANCE_PX = 6
ROTATE_TOLERANCE_DEGREES = 8
CLICK_TOLERANCE_PX = 16
JS_TRIM_CHARACTERS = (
    "\t\n\v\f\r "
    "  "
    "           "
    "  "
    "  　"
    "﻿"
)


class SlideSolution(TypedDict):
    """Jigsaw and drag-drop: the hole's top-left corner in picture pixels."""

    x: float
    y: float


class RotateSolution(TypedDict):
    """Rotate: how far, in degrees, the picture's centre was turned."""

    angle: float


class ClickDot(TypedDict):
    """One character to click: its box in picture pixels."""

    x: float
    y: float
    width: float
    height: float


class ClickSolution(TypedDict):
    """Click: the characters to click, in order."""

    dots: list[ClickDot]


class TypedSolution(TypedDict):
    """Maths and text: the text to type."""

    text: str


def is_dropped_on_hole(hole: SlideSolution, dropped: Point, tolerance: float) -> bool:
    """Port of seepine's slide check: both axes within tolerance of the hole."""
    return abs(hole["x"] - dropped.x) <= tolerance and abs(hole["y"] - dropped.y) <= tolerance


def is_turned_upright(turn: float, picture_angle: float, padding: float) -> bool:
    """Port of seepine's rotate check: the turn plus the picture's angle is within padding of 360."""
    total = math.fmod(turn + picture_angle, 360)
    wrapped = total + 360 if total < 0 else total
    return 360 - padding <= wrapped <= 360 + padding


def are_clicks_on_characters(dots: list[ClickDot], clicks: list[Point], tolerance: float) -> bool:
    """Port of seepine's click check: one click per character, in order, each near its centre."""
    if len(clicks) != len(dots):
        return False
    for dot, click in zip(dots, clicks, strict=True):
        dx = dot["x"] + dot["width"] / 2 - click.x
        dy = dot["y"] + dot["height"] / 2 - click.y
        if dx * dx + dy * dy > tolerance * tolerance:
            return False
    return True


def trim_like_javascript(text: str) -> str:
    """The text without the outer whitespace JavaScript's trim would remove."""
    return text.strip(JS_TRIM_CHARACTERS)


def is_jigsaw_correct(solution: SlideSolution, answer: object) -> bool:
    """Jigsaw: the piece dropped on the hole, within 5 px on each axis."""
    dropped = as_point(answer)
    if dropped is None:
        return False
    return is_dropped_on_hole(solution, dropped, JIGSAW_TOLERANCE_PX)


def is_dragdrop_correct(solution: SlideSolution, answer: object) -> bool:
    """Drag-drop: the piece dropped on the hole, within 6 px on each axis."""
    dropped = as_point(answer)
    if dropped is None:
        return False
    return is_dropped_on_hole(solution, dropped, DRAGDROP_TOLERANCE_PX)


def is_rotate_correct(solution: RotateSolution, answer: object) -> bool:
    """Rotate: the picture turned back to upright, within 8 degrees either way."""
    turn = as_angle(answer)
    if turn is None:
        return False
    return is_turned_upright(turn - ROTATE_TOLERANCE_DEGREES, solution["angle"], ROTATE_TOLERANCE_DEGREES * 2)


def is_click_correct(solution: ClickSolution, answer: object) -> bool:
    """Click: every character clicked in the hint strip's order, each within 16 px of its centre."""
    clicks = as_clicks(answer)
    if clicks is None:
        return False
    return are_clicks_on_characters(solution["dots"], clicks, CLICK_TOLERANCE_PX)


def is_maths_correct(solution: TypedSolution, answer: object) -> bool:
    """Maths: the typed result equals the sum's result after trimming outer spaces."""
    typed = as_typed_text(answer)
    if typed is None:
        return False
    return trim_like_javascript(typed) == solution["text"]


def is_text_correct(solution: TypedSolution, answer: object) -> bool:
    """Text: the typed letters equal the picture's letters, ignoring case and outer spaces."""
    typed = as_typed_text(answer)
    if typed is None:
        return False
    return trim_like_javascript(typed).lower() == solution["text"].lower()


CHECKERS: dict[str, Callable[[Any, object], bool]] = {
    "jigsaw": is_jigsaw_correct,
    "dragdrop": is_dragdrop_correct,
    "rotate": is_rotate_correct,
    "click": is_click_correct,
    "maths": is_maths_correct,
    "text": is_text_correct,
}


def is_correct(variant: str, solution: dict[str, Any], answer: object) -> bool:
    """Whether the answer solves a challenge of the variant; an unknown variant never does."""
    checker = CHECKERS.get(variant)
    if checker is None:
        return False
    return checker(solution, answer)
