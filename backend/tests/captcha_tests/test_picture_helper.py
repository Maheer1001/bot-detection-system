"""captcha.generator and the real Node picture helper."""

import json
import random
import subprocess

import pytest
from captcha_support import (
    GENERATOR_DIR,
    GUARD_SESSION_ID,
    back_to_site,
    make_app,
    pass_cookie_value,
    request_challenge,
    submit_answer,
)

from captcha.checkers import is_correct
from captcha.generator import GeneratorError, NodeGenerator, find_node, parse_helper_output
from captcha.stores import TierAssignments
from captcha.tiers import CAPTCHA_TIERS, VARIANT_IDS

NODE = find_node()
NODE_MODULES = GENERATOR_DIR / "node_modules" / "@seepine" / "captcha"
needs_node = pytest.mark.skipif(
    NODE is None or not NODE_MODULES.is_dir(),
    reason="node or captcha_generator/node_modules is missing (run npm install in captcha_generator/)",
)


def test_the_helper_output_must_hold_a_view_and_a_solution():
    parsed = parse_helper_output('{"view": {"image": "x"}, "solution": {"text": "7"}}')
    assert parsed.solution == {"text": "7"}
    for printed in ["", "[]", '{"view": {}}', '{"view": 1, "solution": {}}', "not json"]:
        with pytest.raises(GeneratorError):
            parse_helper_output(printed)


def test_the_configured_node_command_wins(tmp_path):
    assert find_node("C:/tools/node.exe") == "C:/tools/node.exe"
    generator = NodeGenerator(tmp_path, node_command=str(tmp_path / "missing-node.exe"))
    with pytest.raises(GeneratorError):
        generator.generate("maths")


def test_a_missing_helper_is_reported(tmp_path):
    generator = NodeGenerator(tmp_path / "nowhere", node_command="node")
    with pytest.raises(GeneratorError, match="missing"):
        generator.generate("maths")


def right_answer_for(variant, solution):
    """A correct answer to a solution from the real helper."""
    if variant in ("jigsaw", "dragdrop"):
        return {"x": solution["x"], "y": solution["y"]}
    if variant == "rotate":
        return {"angle": (360 - solution["angle"]) % 360}
    if variant == "click":
        return {"clicks": [{"x": d["x"] + d["width"] / 2, "y": d["y"] + d["height"] / 2} for d in solution["dots"]]}
    return {"text": solution["text"]}


class RecordingGenerator(NodeGenerator):
    """The real helper, remembering the last solution so the test can answer correctly."""

    def generate(self, variant):
        """Run the real helper and keep its solution."""
        generated = super().generate(variant)
        self.last_solution = generated.solution
        return generated


@needs_node
@pytest.mark.parametrize("variant", VARIANT_IDS)
def test_the_real_helper_makes_each_variant_and_its_answer_passes(tmp_path, variant):
    tier = next(name for name, variants in CAPTCHA_TIERS.items() if variant in variants)
    generator = RecordingGenerator(GENERATOR_DIR)
    client = make_app(
        tmp_path,
        generator=generator,
        assignments=TierAssignments(draw_tier=lambda: tier),
        choose_variant=lambda _: variant,
    ).test_client()
    response = request_challenge(client, tier=tier)
    assert response.status_code == 201
    challenge = response.get_json()
    assert challenge["view"]["image"].startswith("data:image/")
    assert json.dumps(generator.last_solution) not in json.dumps(challenge)
    passed = submit_answer(client, challenge, right_answer_for(variant, generator.last_solution))
    assert passed.headers["Location"] == back_to_site(GUARD_SESSION_ID)
    assert pass_cookie_value(passed) is not None


@needs_node
def test_the_real_helper_reports_an_unknown_variant():
    with pytest.raises(GeneratorError, match="unknown variant"):
        NodeGenerator(GENERATOR_DIR).generate("nope")


LIBRARY_VALIDATORS_SCRIPT = """
import { validateClickCaptcha, validateRotateCaptcha, validateSlideCaptcha } from '@seepine/captcha'
let input = ''
for await (const chunk of process.stdin) input += chunk
const cases = JSON.parse(input)
const results = cases.map(({ kind, solution, answer, padding }) => {
  if (kind === 'slide') return validateSlideCaptcha(solution, answer.x, answer.y, { padding })
  if (kind === 'rotate') return validateRotateCaptcha(solution, answer.angle - 8, 16)
  return validateClickCaptcha(solution.dots, answer.clicks, { padding: 16 })
})
process.stdout.write(JSON.stringify(results))
"""


def random_cases(count):
    """Random answers around random solutions for every picture check."""
    rng = random.Random(1234)
    cases = []
    for _ in range(count):
        slide = {"x": rng.randint(0, 250), "y": rng.randint(0, 170)}
        for variant, padding in (("jigsaw", 5), ("dragdrop", 6)):
            answer = {"x": slide["x"] + rng.uniform(-9, 9), "y": slide["y"] + rng.choice([0, rng.uniform(-9, 9)])}
            cases.append(("slide", variant, slide, answer, padding))
        rotate = {"angle": rng.randint(30, 330)}
        near_miss = rng.choice([rng.uniform(-12, 12), rng.randint(-12, 12)])
        whole_turns = rng.choice([0, 360, -360, -720])
        cases.append(("rotate", "rotate", rotate, {"angle": 360 - rotate["angle"] + near_miss + whole_turns}, None))
        dots = [
            {"x": rng.randint(0, 250), "y": rng.randint(0, 170), "width": rng.randint(36, 44), "height": rng.randint(36, 44)}
            for _ in range(rng.randint(4, 5))
        ]
        clicks = [
            {"x": d["x"] + d["width"] / 2 + rng.uniform(-14, 14), "y": d["y"] + d["height"] / 2 + rng.uniform(-14, 14)}
            for d in dots
        ]
        if rng.random() < 0.3:
            clicks.reverse()
        cases.append(("click", "click", {"dots": dots}, {"clicks": clicks}, None))
    return cases


@needs_node
def test_the_python_checks_agree_with_the_library_validators():
    cases = random_cases(400)
    payload = [{"kind": kind, "solution": solution, "answer": answer, "padding": padding} for kind, _, solution, answer, padding in cases]
    finished = subprocess.run(
        [NODE, "--input-type=module", "-e", LIBRARY_VALIDATORS_SCRIPT],
        cwd=GENERATOR_DIR,
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
        check=True,
    )
    library_results = json.loads(finished.stdout)
    python_results = [is_correct(variant, solution, answer) for _, variant, solution, answer, _ in cases]
    assert python_results == library_results
    assert 0 < sum(python_results) < len(python_results)
