"""Run tools/workflow.sh against a fake sprintctl that accepts only real commands."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

pytestmark = [pytest.mark.docs]

# Options as listed by `sprintctl <command> --help`.
FAKE = """
import json, os, sys

ALLOWED = {
    ("reservation", "reserve"): {"--item-id", "--actor", "--session-id", "--role",
                                 "--correlation-ref", "--interrupt-existing", "--json"},
    ("reservation", "touch"): {"--id", "--session-id", "--correlation-ref", "--json"},
    ("reservation", "list"): {"--item-id", "--active-only", "--all", "--json"},
    ("reservation", "release"): {"--id", "--actor", "--json"},
    ("item", "status"): {"--id", "--status", "--actor", "--reason", "--expected-revision", "--json"},
    ("item", "show"): {"--id", "--json"},
    ("sprint", "list"): {"--json"},
}
args = sys.argv[1:]
with open(os.environ["FAKE_LOG"], "a") as log:
    log.write(" ".join(args) + "\\n")
command = tuple(args[:2])
if command not in ALLOWED:
    sys.exit("unknown command: %s" % " ".join(args))
unknown = [a for a in args[2:] if a.startswith("--") and a not in ALLOWED[command]]
if unknown:
    sys.exit("unknown option: %s" % unknown)
if command == ("item", "show"):
    print(json.dumps({"item": {"status": os.environ.get("FAKE_STATUS", "pending")}}))
"""


def run(tmp_path: Path, command: str, **env: str) -> list[str]:
    """Run one helper command in a throwaway copy, so no real .envrc is sourced."""
    (tmp_path / "tools").mkdir(exist_ok=True)
    shutil.copy(ROOT / "tools" / "workflow.sh", tmp_path / "tools" / "workflow.sh")
    (tmp_path / ".envrc").write_text(
        "export SPRINTCTL_BACKEND=served\n"
        f"export SPRINTCTL_DB='{tmp_path}/.sprintctl/sprintctl.db'\n"
        f"export KCTL_DB='{tmp_path}/.kctl/kctl.db'\n"
    )
    fake = tmp_path / "bin" / "sprintctl"
    fake.parent.mkdir(exist_ok=True)
    fake.write_text(f"#!{sys.executable}\n{FAKE}")
    fake.chmod(0o755)
    log = tmp_path / "calls.log"
    log.write_text("")
    result = subprocess.run(
        ["bash", str(tmp_path / "tools" / "workflow.sh"), command],
        env={"PATH": f"{fake.parent}{os.pathsep}{os.environ['PATH']}", "FAKE_LOG": str(log), **env},
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    return log.read_text().splitlines()


def test_resume_and_touch_use_reservations(tmp_path: Path) -> None:
    assert run(tmp_path, "sprint-resume") == ["reservation list --json"]
    assert run(tmp_path, "sprint-resume", ITEM="7") == ["reservation list --json --item-id 7"]
    assert run(tmp_path, "reservation-touch", RESERVATION_ID="3", CODEX_THREAD_ID="s1") == [
        "reservation touch --id 3 --json --session-id s1"
    ]


def test_preflight_reserves_and_activates(tmp_path: Path) -> None:
    assert run(tmp_path, "sprintctl-preflight", ITEM="7", ACTOR="me") == [
        "item show --id 7 --json",
        "reservation reserve --item-id 7 --json --actor me",
        "item show --id 7 --json",
        "item status --id 7 --status active --json",
    ]
    already = run(tmp_path, "sprintctl-preflight", ITEM="7", FAKE_STATUS="active")
    assert not any(call.startswith("item status") for call in already)


def test_close_marks_done_then_releases(tmp_path: Path) -> None:
    assert run(tmp_path, "sprintctl-close", ITEM="7", RESERVATION_ID="3") == [
        "item show --id 7 --json",
        "item status --id 7 --status done --json",
        "reservation release --id 3 --json",
    ]
