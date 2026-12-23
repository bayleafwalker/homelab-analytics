"""The battery-plan page states no more than the published assessment does."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

FRONTEND = Path(__file__).resolve().parents[1] / "apps" / "web" / "frontend"
SUITE = FRONTEND / "unit" / "battery-plan-page.test.cjs"


def test_battery_plan_page_states_no_more_than_the_assessment() -> None:
    node = shutil.which("node")
    if node is None:
        pytest.fail("node is required on PATH for the battery-plan page suite")
    for dep in ("esbuild", "react", "react-dom"):
        if not (FRONTEND / "node_modules" / dep).is_dir():
            pytest.fail(f"missing frontend dependency {dep}; run npm ci in {FRONTEND}")
    try:
        result = subprocess.run(
            [node, "--test", str(SUITE)],
            cwd=FRONTEND,
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        pytest.fail(f"node unit suite timed out after {exc.timeout}s")
    assert result.returncode == 0, result.stdout + result.stderr
