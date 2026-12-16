"""Solves each local-mode captcha variant from the solution capture_init.js reads off the page.

Local mode keeps solutions in the browser, so this only works on the test bench, never in server mode.
"""
from __future__ import annotations

PICTURE = "img[class*=picture__]"


def last(page):
    """The most recent challenge the page created, with its solution."""
    return page.evaluate("() => window.__challenges.at(-1)")


TITLES = {"jigsaw": "Jigsaw slider", "maths": "Solve the sum", "dragdrop": "Drag the piece into place",
          "click": "Click characters in order", "rotate": "Rotate to match", "text": "Type the text"}


def ensure_variant(page, variant):
    """Ask for new challenges until the page shows the wanted variant."""
    for _ in range(8):
        shown = page.locator(".captcha-box__kind").inner_text().strip()
        if (last(page) or {}).get("variant") == variant and shown == TITLES[variant]:
            return
        page.get_by_role("button", name="New challenge").first.click()
        page.wait_for_timeout(1800)
    raise RuntimeError(f"could not get variant {variant}")


_pointer = {"x": 450.0, "y": 700.0, "down": False}


def glide(page, x, y, steps=18, hook=None):
    """Move the mouse in a smooth eased path, recording a frame every few steps."""
    start_x, start_y = _pointer["x"], _pointer["y"]
    frames = max(4, steps // 2) if hook else 1
    for index in range(1, frames + 1):
        t = index / frames
        eased = t * t * (3 - 2 * t)
        page.mouse.move(start_x + (x - start_x) * eased, start_y + (y - start_y) * eased, steps=2)
        _pointer["x"], _pointer["y"] = start_x + (x - start_x) * eased, start_y + (y - start_y) * eased
        if hook:
            hook()
    _pointer["x"], _pointer["y"] = x, y


def type_answer(page, selector, text, hook=None, button_name="Check"):
    """Click the input, type the answer key by key and press Check."""
    box = page.locator(selector).bounding_box()
    glide(page, box["x"] + box["width"] / 2, box["y"] + box["height"] / 2, hook=hook)
    page.mouse.down(); page.mouse.up()
    for character in text:
        page.keyboard.type(character)
        page.wait_for_timeout(140)
        if hook:
            hook()
    check = page.get_by_role("button", name=button_name).first.bounding_box()
    glide(page, check["x"] + check["width"] / 2, check["y"] + check["height"] / 2, steps=12, hook=hook)
    page.mouse.down(); page.mouse.up()


def slide(page, target_of, hook=None):
    """Drag the slider until target_of(page, offset) says stop, easing in on the target."""
    handle = page.locator("[class*=dragBlock__]").first.bounding_box()
    start_x, y = handle["x"] + handle["width"] / 2, handle["y"] + handle["height"] / 2
    glide(page, start_x, y, hook=hook)
    page.mouse.down(); _pointer["down"] = True
    goal = target_of(page, None)
    offset = 0.0
    for _ in range(40):
        offset += (goal - offset) * 0.25 + (1 if goal > offset else -1)
        page.mouse.move(start_x + offset, y)
        _pointer["x"] = start_x + offset
        if hook:
            hook()
        goal = target_of(page, offset)
        if abs(goal - offset) < 0.6:
            break
    page.mouse.move(start_x + goal, y)
    _pointer["x"] = start_x + goal
    page.wait_for_timeout(120)
    if hook:
        hook()
    page.mouse.up(); _pointer["down"] = False


def solve_jigsaw(page, hook=None):
    """Slide the jigsaw piece over its gap."""
    block = last(page)["solution"]["block"]
    picture = page.locator(PICTURE).first.bounding_box()
    target_left = picture["x"] + block["x"]

    def target_of(p, offset):
        """Slider offset that puts the piece over the gap, corrected from where the piece is now."""
        if offset is None:
            return (target_left - picture["x"] - block["dx"]) * 218 / 236
        tile_left = p.evaluate("() => document.querySelectorAll('img')[1].getBoundingClientRect().x")
        return offset + (target_left - tile_left) * 218 / 236

    slide(page, target_of, hook)


def solve_rotate(page, hook=None, flip=False):
    """Slide until the picture is upright."""
    angle = last(page)["solution"]["block"]["angle"]
    wanted = (360 - angle) if flip else angle
    slide(page, lambda p, offset: wanted / 360 * 218, hook)


def solve_dragdrop(page, hook=None):
    """Drag the piece onto its hole."""
    block = last(page)["solution"]["block"]
    picture = page.locator(PICTURE).first.bounding_box()
    tile = page.locator("img").nth(1).bounding_box()
    grab_x, grab_y = tile["x"] + tile["width"] / 2, tile["y"] + tile["height"] / 2
    glide(page, grab_x, grab_y, hook=hook)
    page.mouse.down(); _pointer["down"] = True
    end_x = picture["x"] + block["x"] + block["width"] / 2
    end_y = picture["y"] + block["y"] + block["height"] / 2
    for step in range(1, 25):
        page.mouse.move(grab_x + (end_x - grab_x) * step / 24, grab_y + (end_y - grab_y) * step / 24)
        _pointer["x"], _pointer["y"] = grab_x + (end_x - grab_x) * step / 24, grab_y + (end_y - grab_y) * step / 24
        if hook:
            hook()
    page.mouse.up(); _pointer["down"] = False


def solve_click(page, hook=None):
    """Click the characters in order, then Confirm."""
    dots = sorted(last(page)["solution"]["dots"], key=lambda dot: dot["index"])
    picture = page.locator(PICTURE).first.bounding_box()
    for dot in dots:
        x = picture["x"] + dot["x"] + dot["width"] / 2
        y = picture["y"] + dot["y"] + dot["height"] / 2
        glide(page, x, y, steps=14, hook=hook)
        page.mouse.down(); page.mouse.up()
        _pointer["down"] = True
        page.wait_for_timeout(200)
        if hook:
            hook()
        _pointer["down"] = False
    confirm = page.locator("button").filter(has_text="Confirm").first
    if confirm.count():
        box = confirm.bounding_box()
        glide(page, box["x"] + box["width"] / 2, box["y"] + box["height"] / 2, steps=12, hook=hook)
        page.mouse.down(); page.mouse.up()


def solve_maths(page, hook=None):
    """Type the sum's result."""
    type_answer(page, "input", str(last(page)["solution"]), hook)


def solve_text(page, hook=None):
    """Type the five letters."""
    type_answer(page, "input", str(last(page)["solution"]), hook)
