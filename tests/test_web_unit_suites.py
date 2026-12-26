"""Run the web app's node:test unit suites that no other test runs."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

FRONTEND = Path(__file__).resolve().parents[1] / "apps" / "web" / "frontend"
RUN_ELSEWHERE = {
    "attention-queue",
    "battery-plan-page",
    "onboarding-auto-collapse",
    "operating-horizon-acceptance",
    "operating-picture-availability",
    "redirects",
    "scenario-cashflow-currency",
    "source-row-upload",
}
SUITES = sorted(
    {path.name.removesuffix(".test.cjs") for path in (FRONTEND / "unit").glob("*.test.cjs")}
    - RUN_ELSEWHERE
)


@pytest.mark.parametrize("suite", SUITES)
def test_the_web_unit_suite_passes(suite: str) -> None:
    node = shutil.which("node")
    if node is None:
        pytest.fail("node is required on PATH for the web unit suites")
    for dep in ("esbuild", "react", "react-dom", "next"):
        if not (FRONTEND / "node_modules" / dep).is_dir():
            pytest.fail(f"missing frontend dependency {dep}; run npm ci in {FRONTEND}")
    try:
        result = subprocess.run(
            [node, "--test", str(FRONTEND / "unit" / f"{suite}.test.cjs")],
            cwd=FRONTEND,
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        pytest.fail(f"node unit suite timed out after {exc.timeout}s")
    assert result.returncode == 0, result.stdout + result.stderr
