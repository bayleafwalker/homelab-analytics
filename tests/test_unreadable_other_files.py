"""A lost file of the other kinds: its rows are kept, so it matters only until they are loaded."""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.pipelines import promotion_registry
from tests.take_back_files_support import KINDS, imported, source, upload
from tests.take_back_support import Household, csv
from tests.test_saved_uploads import _fail_once


@pytest.fixture()
def home(tmp_path: Path) -> Household:
    return Household(tmp_path / "home")


def _remove(home: Household, name: str) -> tuple[Path, bytes]:
    [kept] = list((home.root / "landing").rglob(name))
    content = kept.read_bytes()
    kept.unlink()
    return kept, content


@pytest.mark.parametrize("kind", KINDS)
def test_a_lost_file_whose_rows_are_loaded_stops_nothing(home: Household, kind: str) -> None:
    run = imported(home, kind, source(kind, 1, 2), "lost.csv")
    before = home.warehouse()
    _remove(home, "lost.csv")

    assert home.run(run)["file_unreadable"] is False
    account = home.upload(csv(("2026-01-02", "Demo", "Example Shop", "-10.00")))
    assert account.status_code == 201, account.text
    taken = account.json()["run"]["run_id"]
    assert home.take_back(taken).status_code == 200
    assert home.take_back(run).status_code == 200
    assert home.run(run)["file_unreadable"] is False
    assert home.bring_back(run).status_code == 200
    assert home.warehouse()[_fact_table(kind)] == before[_fact_table(kind)]


@pytest.mark.parametrize("kind", KINDS)
def test_a_lost_file_that_was_never_loaded_is_named(
    home: Household, monkeypatch: pytest.MonkeyPatch, kind: str
) -> None:
    _fail_once(monkeypatch, promotion_registry, "load_imported_file", RuntimeError("stopped"))
    assert upload(home, kind, source(kind, 1), "lost.csv").status_code == 500
    run = home.client.get("/runs").json()["runs"][0]["run_id"]
    assert home.run(run)["file_unreadable"] is False
    kept, content = _remove(home, "lost.csv")
    assert home.run(run)["file_unreadable"] is True

    assert home.take_back(run).status_code == 200
    refused = home.bring_back(run)
    assert refused.status_code == 400, refused.text
    assert refused.json()["blocked_reason"] == "unreadable"
    assert "lost.csv" in refused.json()["detail"] and "landing" not in refused.text

    kept.write_bytes(content)
    assert home.run(run)["file_unreadable"] is False
    assert home.bring_back(run).status_code == 200
    assert home.warehouse()[_fact_table(kind)]


def _fact_table(kind: str) -> str:
    return {
        "subscriptions": "fact_subscription_charge",
        "contract_prices": "fact_contract_price",
        "budgets": "fact_budget_target",
        "loans": "fact_loan_repayment",
    }[kind]
