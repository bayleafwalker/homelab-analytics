"""Random take-backs and bring-backs leave the calendar of a fresh install.

The fresh install only ever had the imports that count. All data is invented.
"""

from __future__ import annotations

import random
from pathlib import Path
from typing import Any

import pytest

from tests.take_back_support import Household, assert_same_figures, csv

_HEADER = (
    "booked_at,account_id,counterparty_name,amount,currency,description,"
    "provider_transaction_ref\n"
)


def _linked(*rows: tuple[str, str, str, str, str]) -> bytes:
    lines = [f"{d},{a},{p},{v},EUR,,{ref}\n" for d, a, p, v, ref in rows]
    return (_HEADER + "".join(lines)).encode()


#: name -> (file name, content). Gaps, two spellings, a year change, own moves.
_FILES = {
    "current_1": (
        "current20251201-20251231.csv",
        _linked(
            ("2025-12-03", "Current", "Example Grocer", "-10.00", "A1"),
            ("2025-12-29", "Current", "Own savings", "-100.00", "T1"),
        ),
    ),
    "current_2": (
        "current20260110-20260131.csv",
        _linked(
            ("2026-01-12", "current ", "Example Grocer", "-20.00", "A2"),
            ("2026-01-20", "current ", "Example Employer", "1500.00", "A3"),
        ),
    ),
    "savings": (
        "savings.csv",
        _linked(
            ("2025-12-29", "Savings", "Own current", "100.00", "T1"),
            ("2026-01-02", "Savings", "Example Bank", "1.00", "S2"),
        ),
    ),
    "joint": (
        "joint.csv",
        csv(
            ("2025-12-10", "Joint", "Example Grocer", "-30.00"),
            ("2026-01-28", "Joint", "Example Landlord", "-700.00"),
        ),
    ),
    "two_accounts": (
        "both20251101-20251130.csv",
        csv(
            ("2025-11-02", "Current", "Example Grocer", "-5.00"),
            ("2025-11-28", "Joint", "Example Grocer", "-6.00"),
        ),
    ),
}
_FILES["ahead"] = (
    "ahead.csv",
    csv(
        ("2025-12-12", "Joint", "Example Grocer", "-3.00"),
        ("2099-01-02", "Joint", "Example Landlord", "-800.00"),
    ),
)
_MONTHS = ("2025-11", "2025-12", "2026-01", "2099-01")


def _views(home: Household) -> list[Any]:
    views = [
        home.client.get("/reports/almanac/month", params={"month": month}).json()
        for month in _MONTHS
    ]
    for view in views:
        view.pop("today")
    return [
        *views,
        home.client.get("/reports/almanac/day", params={"date": "2025-12-29"}).json(),
    ]


def _fail(*args: object) -> None:
    raise RuntimeError("published store is gone")


def _run_sequence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, seed: int, steps: int
) -> None:
    #: The step whose publication fails, if it uploads.
    failing = steps // 3
    pick = random.Random(seed)
    home = Household(tmp_path / "changed")
    runs: dict[str, str] = {}
    out: set[str] = set()
    order: list[str] = []
    for step in range(steps):
        choices = [("upload", name) for name in _FILES if name not in runs]
        choices += [("take_back", name) for name in runs if name not in out]
        choices += [("bring_back", name) for name in out]
        action, name = pick.choice(choices)
        if action == "upload":
            file_name, content = _FILES[name]
            if step == failing:
                with monkeypatch.context() as failed:
                    failed.setattr(home.install.published, "replace_together", _fail)
                    home.upload(content, file_name)
                [runs[name]] = [
                    run["run_id"]
                    for run in home.client.get("/runs").json()["runs"]
                    if run["file_name"] == file_name
                ]
                assert home.client.get("/reports/almanac/month").status_code == 503
                home.restart()
            else:
                runs[name] = home.imported(content, file_name)
            order.append(name)
        else:
            response = getattr(home, action)(runs[name])
            assert response.status_code == 200, (seed, step, action, name, response.text)
            out.symmetric_difference_update({name})

        never = Household(tmp_path / f"never{step}")
        for kept in order:
            if kept not in out:
                never.imported(_FILES[kept][1], _FILES[kept][0])
        if step == failing:
            never.restart()
            home.restart()
        if len(out) < len(runs):
            assert_same_figures(home, never)
        assert _views(home) == _views(never), (seed, step, action, name)


def test_a_short_sequence(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _run_sequence(tmp_path, monkeypatch, seed=1, steps=7)


@pytest.mark.slow
@pytest.mark.parametrize("seed", range(2, 12))
def test_long_sequences(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, seed: int
) -> None:
    _run_sequence(tmp_path, monkeypatch, seed=seed, steps=12)
