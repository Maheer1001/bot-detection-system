"""Builds media/demo.gif from the frames record.py captured: a scoring slide, six solved puzzles, a decision slide.

Uses Segoe UI when present, otherwise DejaVu Sans; set DEMO_FONT and DEMO_FONT_BOLD to choose others.
"""
import json
import math
import os
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
FRAMES = HERE / "frames"
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent.parent / "media" / "demo.gif"

S = 2
W, H = 840, 520
BG = (244, 245, 250)
INK = (17, 24, 39)
BODY = (75, 85, 99)
MUTED = (140, 148, 163)
NAVY = (31, 41, 55)
PURPLE = (147, 51, 234)
GREEN = (22, 163, 74)
EDGE = (222, 226, 236)
TIER_COLOURS = {"Trusted": GREEN, "Easy": (37, 99, 235), "Medium": (217, 119, 6), "Hard": (220, 38, 38)}

FONT_CHOICES = {
    False: [os.getenv("DEMO_FONT"), "C:/Windows/Fonts/segoeui.ttf", "DejaVuSans.ttf"],
    True: [os.getenv("DEMO_FONT_BOLD"), "C:/Windows/Fonts/segoeuib.ttf", "DejaVuSans-Bold.ttf"],
}


def font(size, bold=False):
    """The first available font of the given weight, at the drawing scale."""
    for choice in filter(None, FONT_CHOICES[bold]):
        try:
            return ImageFont.truetype(choice, size * S)
        except OSError:
            continue
    return ImageFont.load_default(size * S)


PUZZLES = [
    ("jigsaw", "Easy", "Jigsaw slider", "Slide the piece into its gap."),
    ("maths", "Easy", "Solve the sum", "Three digits and two signs, drawn in a hand-written font under noise lines."),
    ("dragdrop", "Medium", "Drag the piece into place", "Pick the piece up and drop it where it fits."),
    ("click", "Medium", "Click characters in order", "Find the characters in the picture and click them in the order shown."),
    ("rotate", "Hard", "Rotate to match", "Turn the picture upright with the slider."),
    ("text", "Hard", "Type the text", "Five letters bent along sine waves and reduced to their outlines."),
]


def wrap(draw, text, face, width):
    """Split text into lines that fit the width."""
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}".strip()
        if draw.textlength(trial, font=face) <= width:
            line = trial
        else:
            lines.append(line)
            line = word
    lines.append(line)
    return lines


def paragraph(draw, xy, text, face, fill, width, spacing=1.38):
    """Draw wrapped text and return the y just below it."""
    x, y = xy
    for line in wrap(draw, text, face, width):
        draw.text((x, y), line, font=face, fill=fill)
        y += face.size * spacing
    return y


def chip(draw, xy, text, colour, filled=False, tick=False):
    """Draw a rounded label and return the x just after it."""
    face = font(12, bold=True)
    x, y = xy
    indent = 18 * S if tick else 0
    width = draw.textlength(text, font=face) + 20 * S + indent
    box = (x, y, x + width, y + 24 * S)
    if filled:
        draw.rounded_rectangle(box, radius=12 * S, fill=colour)
        if tick:
            draw.line([(x + 10 * S, y + 12 * S), (x + 14 * S, y + 16.5 * S), (x + 21 * S, y + 7.5 * S)], fill=(255, 255, 255), width=2 * S + 1, joint="curve")
        draw.text((x + 10 * S + indent, y + 4 * S), text, font=face, fill=(255, 255, 255))
    else:
        draw.rounded_rectangle(box, radius=12 * S, outline=colour, width=S + 1, fill=(255, 255, 255))
        draw.text((x + 10 * S, y + 4 * S), text, font=face, fill=colour)
    return x + width + 8 * S


def progress(draw, index, total):
    """Draw the slide-position dots along the bottom."""
    x, y = 40 * S, (H - 40) * S
    for dot in range(total):
        colour = NAVY if dot == index else EDGE
        draw.rounded_rectangle((x, y, x + (22 if dot == index else 8) * S, y + 8 * S), radius=4 * S, fill=colour)
        x += (30 if dot == index else 16) * S


def cursor(draw, x, y, down):
    """Draw a mouse pointer, ringed while the button is held."""
    if down:
        draw.ellipse((x - 14 * S, y - 14 * S, x + 14 * S, y + 14 * S), outline=PURPLE, width=3 * S)
    arrow = [(0, 0), (0, 17), (4.5, 13), (7.5, 19.5), (10, 18.5), (7, 12), (12.5, 12)]
    points = [(x + px * S * 1.1, y + py * S * 1.1) for px, py in arrow]
    draw.polygon(points, fill=(255, 255, 255))
    draw.line(points + [points[0]], fill=INK, width=S + 1, joint="curve")


def canvas():
    """A blank slide at the drawing scale."""
    image = Image.new("RGB", (W * S, H * S), BG)
    return image, ImageDraw.Draw(image)


def finish(image):
    """Scale a slide down to the GIF size."""
    return image.resize((W, H), Image.LANCZOS)


PANEL_X, PANEL_W = 40, 300
CARD_AREA = (380, 24, W - 24, H - 24)


def puzzle_frame(index, frame_path, pointer, passed):
    """One frame of a puzzle clip: caption on the left, the captcha box and pointer on the right."""
    variant, tier, title, body = PUZZLES[index]
    image, draw = canvas()
    draw.text((PANEL_X * S, 56 * S), f"{tier.upper()} TIER  ·  {index + 1} OF {len(PUZZLES)}", font=font(12, bold=True), fill=TIER_COLOURS[tier])
    y = paragraph(draw, (PANEL_X * S, 82 * S), title, font(26, bold=True), INK, PANEL_W * S, 1.25)
    y = paragraph(draw, (PANEL_X * S, y + 10 * S), body, font(15), BODY, PANEL_W * S)
    y = paragraph(draw, (PANEL_X * S, y + 18 * S), "The less human a visit looks, the harder the tier it gets. Each tier has two puzzle types, all from open-source libraries.", font(13), MUTED, PANEL_W * S)
    if passed:
        chip(draw, (PANEL_X * S, y + 18 * S), "Passed", GREEN, filled=True, tick=True)
    progress(draw, index + 1, len(PUZZLES) + 2)

    shot = Image.open(frame_path).convert("RGB")
    left, top, right, bottom = (v * S for v in CARD_AREA)
    scale = min((right - left) / shot.width, (bottom - top) / shot.height, 1.0)
    shot = shot.resize((round(shot.width * scale), round(shot.height * scale)), Image.LANCZOS)
    x = left + (right - left - shot.width) // 2
    y_card = top + (bottom - top - shot.height) // 2
    draw.rounded_rectangle((x - S, y_card - S, x + shot.width + S, y_card + shot.height + S), radius=18 * S, fill=EDGE)
    mask = Image.new("L", shot.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, shot.width - 1, shot.height - 1), radius=18 * S, fill=255)
    image.paste(shot, (x, y_card), mask)
    if pointer is not None:
        cursor(draw, x + pointer["x"] * 2 * scale, y_card + pointer["y"] * 2 * scale, pointer["down"])
    return finish(image)


def box(draw, xywh, title, subtitle, colour=NAVY, title_fill=INK):
    """Draw a diagram box with a title and an optional subtitle."""
    x, y, w, h = (v * S for v in xywh)
    draw.rounded_rectangle((x, y, x + w, y + h), radius=10 * S, fill=(255, 255, 255), outline=colour, width=S + 1)
    face, small = font(14, bold=True), font(11)
    draw.text((x + w / 2, y + h / 2 - (8 * S if subtitle else 0)), title, font=face, fill=title_fill, anchor="mm")
    if subtitle:
        draw.text((x + w / 2, y + h / 2 + 11 * S), subtitle, font=small, fill=BODY, anchor="mm")


def arrow(draw, start, end, label=None):
    """Draw an arrow between two points."""
    (x1, y1), (x2, y2) = [(a * S, b * S) for a, b in (start, end)]
    draw.line((x1, y1, x2, y2), fill=MUTED, width=2 * S)
    angle = math.atan2(y2 - y1, x2 - x1)
    back, side = 9 * S, 5 * S
    bx, by = x2 - back * math.cos(angle), y2 - back * math.sin(angle)
    head = [(x2, y2), (bx - side * math.sin(angle), by + side * math.cos(angle)), (bx + side * math.sin(angle), by - side * math.cos(angle))]
    draw.polygon(head, fill=MUTED)
    if label:
        draw.text(((x1 + x2) / 2, min(y1, y2) - 10 * S), label, font=font(11), fill=MUTED, anchor="mm")


def scoring_slide():
    """The opening slide: how a visit is scored and what each tier means."""
    image, draw = canvas()
    draw.text((PANEL_X * S, 40 * S), "BOT DETECTION  ·  HOW A VISIT IS SCORED", font=font(12, bold=True), fill=PURPLE)
    draw.text((PANEL_X * S, 62 * S), "BotBuster tells people from bots by how they move and type", font=font(24, bold=True), fill=INK)
    paragraph(draw, (PANEL_X * S, 104 * S), "A guard in front of the website injects a scanner into every page. Two small neural networks score the mouse and keystroke stream, and the score decides whether the visitor goes straight through or gets a captcha, and how hard.", font(14), BODY, 740 * S)

    row = 210
    box(draw, (40, row, 140, 62), "Website guard", "reverse proxy")
    arrow(draw, (180, row + 31), (214, row + 31))
    box(draw, (214, row, 150, 62), "Scanner", "streams over a websocket")
    arrow(draw, (364, row + 31), (398, row + 31))
    box(draw, (398, row, 170, 62), "Two 1D CNNs", "one mouse, one keystrokes")
    arrow(draw, (568, row + 31), (602, row + 31))
    box(draw, (602, row, 196, 62), "p(human)", "averaged over windows")

    tiers = [("Trusted", "≥ 0.75", "straight through"), ("Easy", "≥ 0.55", "captcha"), ("Medium", "≥ 0.30", "captcha"), ("Hard", "< 0.30", "captcha")]
    arrow(draw, (700, row + 62), (700, row + 104))
    x = 40
    for name, threshold, outcome in tiers:
        box(draw, (x, 340, 176, 70), name, f"{threshold}  ·  {outcome}", colour=TIER_COLOURS[name], title_fill=TIER_COLOURS[name])
        x += 190
    paragraph(draw, (40 * S, 430 * S), "Trained on labelled human and bot sessions, including the public BOUN mouse-dynamics and free-text keystroke datasets.", font(13), MUTED, 760 * S)
    progress(draw, 0, len(PUZZLES) + 2)
    return finish(image)


def decision_slide():
    """The closing slide: what happens after a right answer."""
    image, draw = canvas()
    draw.text((PANEL_X * S, 40 * S), "AFTER A RIGHT ANSWER", font=font(12, bold=True), fill=PURPLE)
    draw.text((PANEL_X * S, 62 * S), "Solving the puzzle is not enough on its own", font=font(24, bold=True), fill=INK)
    paragraph(draw, (PANEL_X * S, 104 * S), "The scanner also runs on the captcha page, so the server re-scores the visit from how this puzzle was solved. It never trusts a result reported by the browser.", font(14), BODY, 760 * S)

    box(draw, (40, 210, 190, 62), "Right answer", "checked on the server")
    arrow(draw, (230, 241), (276, 241))
    box(draw, (276, 210, 220, 62), "Re-score the visit", "from the puzzle's capture")
    arrow(draw, (496, 226), (560, 196))
    arrow(draw, (496, 256), (560, 290))
    box(draw, (560, 160, 238, 62), "Back to the site", "signed pass cookie", colour=GREEN, title_fill=GREEN)
    box(draw, (560, 262, 238, 62), "Another captcha", "still looks like a bot", colour=TIER_COLOURS["Hard"], title_fill=TIER_COLOURS["Hard"])

    rules = ["3 tries and 120 seconds per challenge", "Answers never leave the server", "Tier kept 30 minutes: reloads cannot re-roll it"]
    x = 40 * S
    for rule in rules:
        x = chip(draw, (x, 372 * S), rule, NAVY)
    progress(draw, len(PUZZLES) + 1, len(PUZZLES) + 2)
    return finish(image)


def crossfade(a, b, steps=5):
    """Blended frames between two slides."""
    return [Image.blend(a, b, (i + 1) / (steps + 1)) for i in range(steps)]


def build():
    """Assemble every slide and clip and write the GIF."""
    frames, durations = [], []

    def add(image, ms):
        """Append a frame shown for the given milliseconds."""
        frames.append(image)
        durations.append(ms)

    clip_starts = []

    def transition_to(image):
        """Start a new clip, crossfading from the last frame."""
        clip_starts.append(len(frames))
        if frames:
            for blended in crossfade(frames[-1], image):
                add(blended, 45)

    intro = scoring_slide()
    clip_starts.append(0)
    add(intro, 5200)

    for index, (variant, *_rest) in enumerate(PUZZLES):
        folder = FRAMES / variant
        meta = json.loads((folder / "meta.json").read_text())
        assert meta["passed"], f"{variant} was not passed in the recording"
        shots = sorted(folder.glob("[0-9][0-9][0-9].png"))
        pointers = meta["pointer"]
        first = puzzle_frame(index, shots[0], pointers[0], False)
        transition_to(first)
        add(first, 1500)
        for shot, pointer in zip(shots[1:], pointers[1:]):
            add(puzzle_frame(index, shot, pointer, False), 55)
        add(puzzle_frame(index, shots[-1], pointers[-1], True), 1500)

    outro = decision_slide()
    transition_to(outro)
    add(outro, 5200)
    transition_to(intro)

    palette_frames = []
    for start, end in zip(clip_starts, clip_starts[1:] + [len(frames)]):
        clip = frames[start:end]
        sample = clip[:: max(1, len(clip) // 12)]
        sheet = Image.new("RGB", (W, H * len(sample)))
        for row, frame in enumerate(sample):
            sheet.paste(frame, (0, row * H))
        palette = sheet.quantize(colors=255, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
        palette_frames.extend(frame.quantize(palette=palette, dither=Image.Dither.NONE) for frame in clip)
    palette_frames[0].save(OUT, save_all=True, append_images=palette_frames[1:], duration=durations, loop=0, optimize=True, disposal=1)
    print(OUT, len(frames), "frames", round(OUT.stat().st_size / 1e6, 2), "MB", round(sum(durations) / 1000, 1), "s")


if __name__ == "__main__":
    build()
