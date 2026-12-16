"""Records frames of each captcha variant being solved on the frontend's local-mode test bench.

Needs the frontend dev server (`npm run dev` in react_frontend/) and `pip install -r requirements.txt`
plus `python -m playwright install chromium`. Pass variant names to record only those.
"""
import json
import os
import shutil
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

import solvers

HERE = Path(__file__).resolve().parent
OUT = HERE / "frames"
PAGE_URL = os.getenv("DEMO_PAGE_URL") or "http://localhost:5173/"
PLAN = [("easy", "jigsaw", solvers.solve_jigsaw), ("easy", "maths", solvers.solve_maths),
        ("medium", "dragdrop", solvers.solve_dragdrop), ("medium", "click", solvers.solve_click),
        ("hard", "rotate", lambda page, hook: solvers.solve_rotate(page, hook, flip=True)), ("hard", "text", solvers.solve_text)]

def record(browser, tier, variant, solve):
    """Solve one variant, saving a PNG of the captcha box and the pointer position for every frame."""
    folder = OUT / variant
    shutil.rmtree(folder, ignore_errors=True); folder.mkdir(parents=True)
    ctx = browser.new_context(viewport={"width": 900, "height": 760}, device_scale_factor=2)
    ctx.add_init_script(path=str(HERE / "capture_init.js"))
    page = ctx.new_page(); page.goto(f"{PAGE_URL}?tier={tier}")
    page.wait_for_selector(".captcha-box__widget img"); page.wait_for_timeout(1500)
    solvers.ensure_variant(page, variant)
    page.wait_for_function("() => [...document.querySelectorAll('.captcha-box img')].every(i => i.complete && i.naturalWidth)")
    page.wait_for_timeout(1200)
    box = page.locator(".captcha-box").bounding_box()
    clip = {"x": box["x"] - 14, "y": box["y"] - 14, "width": box["width"] + 28, "height": box["height"] + 28}
    frames = []
    solvers._pointer.update({"x": clip["x"] + clip["width"] * 0.9, "y": clip["y"] + clip["height"] * 0.95, "down": False})
    page.mouse.move(solvers._pointer["x"], solvers._pointer["y"])
    page.wait_for_timeout(300)
    def hook():
        """Capture the current frame while the captcha box is still on the page."""
        if not page.locator(".captcha-box").count():
            return
        path = folder / f"{len(frames):03d}.png"
        page.screenshot(path=str(path), clip=clip)
        frames.append({"x": solvers._pointer["x"] - clip["x"], "y": solvers._pointer["y"] - clip["y"], "down": solvers._pointer["down"]})
    hook()
    solve(page, hook)
    page.wait_for_timeout(1500)
    passed = "captcha passed" in page.locator("body").inner_text()
    ctx.close()
    (folder / "meta.json").write_text(json.dumps({"variant": variant, "tier": tier, "passed": passed, "clip": clip, "pointer": frames}))
    return {"variant": variant, "tier": tier, "frames": len(frames), "passed": passed}

if __name__ == "__main__":
    wanted = sys.argv[1:]
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for tier, variant, solve in PLAN:
            if wanted and variant not in wanted:
                continue
            for attempt in range(3):
                try:
                    result = record(browser, tier, variant, solve)
                except Exception as error:
                    print(variant, "error", str(error)[:300])
                    continue
                if result["passed"]:
                    break
            print(result)
        browser.close()
