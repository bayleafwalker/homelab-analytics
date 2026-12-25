"""Past months at ``/?asof=<month>`` survive any order of taking back.

All data here is synthetic.
"""

from __future__ import annotations

import json
import random
from pathlib import Path

import pytest

from packages.pipelines.reporting_snapshots import SNAPSHOT_TABLE
from tests.take_back_files_support import imported, source
from tests.take_back_support import Household, csv
from tests.test_overlapping_file_kinds import op_export

FILES = {
    "Current": op_export("2026-01-02", "2026-01-15"),
    "Joint": op_export("2026-01-03", "2026-02-11"),
    "Savings": op_export("2026-01-04", "2026-02-20", "2026-03-02"),
    "Card": csv(("2026-01-02", "Card", "Shop", "-9.00"), ("2026-04-03", "Card", "Shop", "-4.00")),
}


def shown(home: Household) -> dict[str, dict[tuple[str, str], object]]:
    """What each past month shows, in the warehouse and in the published copy."""
    stores = {"warehouse": home.install.warehouse, "published": home.install.published.store}
    return {
        name: {
            (row["publication_key"], row["reference_month"]): json.loads(row["rows_json"])
            for row in store.fetchall_dicts(f"SELECT * FROM {SNAPSHOT_TABLE}")
        }
        for name, store in stores.items()
    }


def subscriptions(home: Household, *rows: int) -> str:
    return imported(home, "subscriptions", source("subscriptions", *rows))


def load(home: Household, names: list[str]) -> dict[str, str]:
    return {
        name: home.imported(FILES[name], account=None if name == "Card" else name)
        for name in names
    }


def change(home: Household, run_id: str, *, back: bool) -> None:
    response = home.bring_back(run_id) if back else home.take_back(run_id)
    assert response.status_code == 200, response.text


def test_past_months_return_when_all_four_accounts_do(tmp_path: Path) -> None:
    home = Household(tmp_path / "home")
    runs = load(home, ["Current", "Joint", "Savings", "Card"])
    before = shown(home)
    assert {month for _, month in before["warehouse"]} == {"2026-01", "2026-02", "2026-03", "2026-04"}
    for name in ("Savings", "Card", "Joint", "Current"):
        change(home, runs[name], back=False)
    assert shown(home) == {"warehouse": {}, "published": {}}
    for name in ("Current", "Card", "Joint", "Savings"):
        change(home, runs[name], back=True)
    assert shown(home) == before


@pytest.mark.parametrize("seed", range(12))
def test_past_months_return_in_any_order(tmp_path: Path, seed: int) -> None:
    pick = random.Random(seed)
    home = Household(tmp_path / "home")
    order = pick.sample(sorted(FILES), len(FILES))
    runs = load(home, order[:2])
    runs["Subscriptions"] = subscriptions(home, 1, 2)
    runs |= load(home, order[2:])
    runs["More subscriptions"] = subscriptions(home, 3)
    order = list(runs)
    before = shown(home)
    out: set[str] = set()
    for _ in range(pick.randint(3, 9)):
        name = pick.choice(order)
        change(home, runs[name], back=name in out)
        out ^= {name}
    for name in pick.sample(sorted(out), len(out)):
        change(home, runs[name], back=True)
    assert shown(home) == before, order


@pytest.mark.parametrize("kept", [1, 2, 3])
def test_taking_back_the_last_files_equals_never_having_them(tmp_path: Path, kept: int) -> None:
    order = ["Current", "Joint", "Savings", "Card"]
    home, other = Household(tmp_path / "home"), Household(tmp_path / "other")
    runs = load(home, order)
    load(other, order[:kept])
    for name in order[kept:]:
        change(home, runs[name], back=False)
    assert shown(home) == shown(other)


def test_months_saved_by_the_previous_release_return_too(tmp_path: Path) -> None:
    home = Household(tmp_path / "home")
    runs = load(home, ["Current", "Joint", "Savings", "Card"])
    home.install.warehouse.execute("DROP TABLE IF EXISTS reporting_publication_snapshot_capture")
    before = shown(home)
    for name in ("Savings", "Card", "Joint", "Current"):
        change(home, runs[name], back=False)
    for name in ("Current", "Card", "Joint", "Savings"):
        change(home, runs[name], back=True)
    assert shown(home) == before


def test_a_subscription_taken_back_stays_out_when_an_account_changes(tmp_path: Path) -> None:
    home = Household(tmp_path / "home")
    runs = load(home, ["Current", "Joint"])
    file = subscriptions(home, 1)
    before = shown(home)
    change(home, file, back=False)
    change(home, runs["Current"], back=False)
    change(home, runs["Current"], back=True)
    summary = ("mart_subscription_summary", "2026-02")
    assert summary in before["published"]
    assert not any(summary in months for months in shown(home).values())
    change(home, file, back=True)
    assert shown(home) == before
