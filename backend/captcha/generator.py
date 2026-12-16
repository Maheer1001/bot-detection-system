"""Runs the Node picture helper in captcha_generator/ to make one challenge."""

import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

GENERATE_SCRIPT = Path("src") / "generate.js"

TIMEOUT_SECONDS = 20
MAX_ERROR_LENGTH = 300


class GeneratorError(RuntimeError):
    """The helper could not be started, failed or printed something unusable."""


@dataclass(frozen=True)
class GeneratedChallenge:
    """What the helper made: view for the page and solution for the checker."""

    view: dict[str, Any]
    solution: dict[str, Any]


class ChallengeGenerator(Protocol):
    """Anything that makes a challenge for a variant: the Node helper, or a stand-in in tests."""

    def generate(self, variant: str) -> GeneratedChallenge:
        """A new challenge of the variant; raises GeneratorError when it cannot make one."""
        ...


def find_node(node_command: str | None = None) -> str | None:
    """The Node executable to run, or None when there is none."""
    if node_command:
        return node_command
    search_path = os.pathsep.join([str(Path(sys.executable).parent), os.environ.get("PATH", "")])
    return shutil.which("node", path=search_path)


def parse_helper_output(stdout: str) -> GeneratedChallenge:
    """The generated challenge from the helper's stdout."""
    try:
        printed = json.loads(stdout)
    except ValueError as error:
        raise GeneratorError("the picture helper printed something that is not JSON") from error
    if not isinstance(printed, dict):
        raise GeneratorError("the picture helper printed JSON that is not an object")
    view = printed.get("view")
    solution = printed.get("solution")
    if not isinstance(view, dict) or not isinstance(solution, dict):
        raise GeneratorError("the picture helper's JSON has no view or solution object")
    return GeneratedChallenge(view=view, solution=solution)


class NodeGenerator:
    """Makes challenges by running the picture helper once per challenge."""

    def __init__(self, generator_dir: Path, node_command: str | None = None, timeout: float = TIMEOUT_SECONDS) -> None:
        """Remember where the helper lives and which Node to run it with."""
        self.generator_dir = Path(generator_dir)
        self.node_command = node_command
        self.timeout = timeout

    def generate(self, variant: str) -> GeneratedChallenge:
        """Run the helper for one variant and return its view and solution."""
        node = find_node(self.node_command)
        if node is None:
            raise GeneratorError("node was not found; run nodeenv -p in the backend venv or set CAPTCHA_NODE")
        script = self.generator_dir / GENERATE_SCRIPT
        if not script.is_file():
            raise GeneratorError(f"the picture helper is missing: {script}")
        return parse_helper_output(self._run_helper(node, script, variant))

    def _run_helper(self, node: str, script: Path, variant: str) -> str:
        """The helper's stdout for one variant; raises GeneratorError when it cannot run or fails."""
        try:
            finished = subprocess.run(
                [node, str(script), variant],
                cwd=self.generator_dir,
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=self.timeout,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            raise GeneratorError(f"the picture helper could not run: {error}") from error
        if finished.returncode != 0:
            message = finished.stderr.strip()[:MAX_ERROR_LENGTH] or f"exit status {finished.returncode}"
            raise GeneratorError(f"the picture helper failed: {message}")
        return finished.stdout
