"""captcha.checkers: whether an answer solves each variant's solution, including malformed answers."""

import pytest

from captcha.checkers import is_correct

SLIDE = {"x": 100, "y": 50}
CLICK = {"dots": [{"x": 10, "y": 20, "width": 40, "height": 40}, {"x": 200, "y": 100, "width": 38, "height": 38}]}


@pytest.mark.parametrize("variant, tolerance", [("jigsaw", 5), ("dragdrop", 6)])
def test_slide_checks_accept_a_drop_within_tolerance_on_each_axis(variant, tolerance):
    assert is_correct(variant, SLIDE, {"x": 100, "y": 50})
    assert is_correct(variant, SLIDE, {"x": 100 + tolerance, "y": 50 - tolerance})
    assert is_correct(variant, SLIDE, {"x": 100 - tolerance, "y": 50 + tolerance})
    assert is_correct(variant, SLIDE, {"x": 100.5, "y": 49.5})
    assert not is_correct(variant, SLIDE, {"x": 100 + tolerance + 0.01, "y": 50})
    assert not is_correct(variant, SLIDE, {"x": 100, "y": 50 - tolerance - 1})
    assert not is_correct(variant, SLIDE, {"x": 120, "y": 50})


@pytest.mark.parametrize(
    "answer",
    [
        {"x": "100", "y": 50},
        {"x": True, "y": 50},
        {"x": 100},
        {"x": None, "y": 50},
        [100, 50],
        "100,50",
        None,
        {"x": 10**400, "y": 50},
    ],
)
def test_slide_checks_refuse_malformed_answers(answer):
    assert not is_correct("jigsaw", SLIDE, answer)


def test_rotate_accepts_eight_degrees_below_to_just_under_eight_above_the_exact_turn():
    solution = {"angle": 100}
    exact = 360 - 100
    assert is_correct("rotate", solution, {"angle": exact})
    assert is_correct("rotate", solution, {"angle": exact + 7})
    assert is_correct("rotate", solution, {"angle": exact + 7.99})
    assert is_correct("rotate", solution, {"angle": exact - 8})
    assert not is_correct("rotate", solution, {"angle": exact + 8})
    assert not is_correct("rotate", solution, {"angle": exact - 8.01})
    assert not is_correct("rotate", solution, {"angle": exact + 40})
    assert is_correct("rotate", solution, {"angle": exact + 360})
    assert is_correct("rotate", solution, {"angle": exact - 360})
    assert is_correct("rotate", solution, {"angle": -100})
    assert not is_correct("rotate", solution, {"angle": "260"})
    assert not is_correct("rotate", solution, {"turn": 260})


def test_rotate_wraps_negative_totals_as_javascript_does():
    solution = {"angle": 30}
    assert is_correct("rotate", solution, {"angle": -30})
    assert is_correct("rotate", solution, {"angle": -37})
    assert not is_correct("rotate", solution, {"angle": -39})


def test_click_accepts_each_character_within_sixteen_pixels_of_its_centre_in_order():
    assert is_correct("click", CLICK, {"clicks": [{"x": 30, "y": 40}, {"x": 219, "y": 119}]})
    assert is_correct("click", CLICK, {"clicks": [{"x": 46, "y": 40}, {"x": 219, "y": 103}]})
    assert is_correct("click", CLICK, {"clicks": [{"x": 30 + 11.3, "y": 40 + 11.3}, {"x": 219, "y": 119}]})
    assert not is_correct("click", CLICK, {"clicks": [{"x": 46.01, "y": 40}, {"x": 219, "y": 119}]})
    assert not is_correct("click", CLICK, {"clicks": [{"x": 30 + 11.4, "y": 40 + 11.4}, {"x": 219, "y": 119}]})


def test_click_refuses_another_order_count_or_shape():
    assert not is_correct("click", CLICK, {"clicks": [{"x": 219, "y": 119}, {"x": 30, "y": 40}]})
    assert not is_correct("click", CLICK, {"clicks": [{"x": 30, "y": 40}]})
    assert not is_correct("click", CLICK, {"clicks": [{"x": 30, "y": 40}, {"x": 219, "y": 119}, {"x": 1, "y": 1}]})
    assert not is_correct("click", CLICK, {"clicks": "all of them"})
    assert not is_correct("click", CLICK, {"clicks": [{"x": 30, "y": 40}, {"x": 219}]})
    assert not is_correct("click", CLICK, {"clicks": [{"x": 30, "y": 40}] * 11})


def test_maths_accepts_the_result_with_outer_spaces_only():
    solution = {"text": "7"}
    assert is_correct("maths", solution, {"text": "7"})
    assert is_correct("maths", solution, {"text": " \t7\n "})
    assert not is_correct("maths", solution, {"text": "07"})
    assert not is_correct("maths", solution, {"text": "7.0"})
    assert not is_correct("maths", solution, {"text": "8"})
    assert not is_correct("maths", solution, {"text": 7})
    assert not is_correct("maths", solution, None)
    assert not is_correct("maths", solution, {"text": "7" + " " * 32})


def test_text_ignores_case_and_outer_spaces():
    solution = {"text": "abcde"}
    assert is_correct("text", solution, {"text": " ABCDE "})
    assert is_correct("text", solution, {"text": "aBcDe"})
    assert not is_correct("text", solution, {"text": "abcd"})
    assert not is_correct("text", solution, {"text": "a b c d e"})
    assert not is_correct("text", solution, {"text": ["abcde"]})


def test_an_unknown_variant_is_never_correct():
    assert not is_correct("nope", {"text": "7"}, {"text": "7"})
