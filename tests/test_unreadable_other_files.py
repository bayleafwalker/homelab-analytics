"""A lost file of the other kinds: its rows are kept, so it matters only until they are loaded."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from packages.pipelines import promotion_registry
from packages.pipelines.imported_files import kept_file_bytes
from packages.storage.blob import FilesystemBlobStore
from tests.take_back_files_support import KINDS, imported, source, upload
from tests.take_back_support import Household, csv
from tests.test_saved_uploads import _fail_once


@pytest.fixture()
def home(tmp_path: Path) -> Household:
    return Household(tmp_path / "home")


def _damage(home: Household, name: str, how: str) -> tuple[Path, bytes]:
    [kept] = list((home.root / "landing").rglob(name))
    content = kept.read_bytes()
    if how == "gone":
        kept.unlink()
    elif how == "emptied":
        kept.write_bytes(b"")
    else:
        kept.write_bytes(b"".join(content.splitlines(keepends=True)[:-1]))
    return kept, content


DAMAGE = pytest.mark.parametrize("how", ["gone", "emptied", "cut"])


@DAMAGE
@pytest.mark.parametrize("kind", KINDS)
def test_a_lost_file_whose_rows_are_loaded_stops_nothing(
    home: Household, kind: str, how: str
) -> None:
    run = imported(home, kind, source(kind, 1, 2), "lost.csv")
    before = home.warehouse()
    _damage(home, "lost.csv", how)

    assert home.run(run)["file_unreadable"] is False
    account = home.upload(csv(("2026-01-02", "Demo", "Example Shop", "-10.00")))
    assert account.status_code == 201, account.text
    taken = account.json()["run"]["run_id"]
    assert home.take_back(taken).status_code == 200
    assert home.take_back(run).status_code == 200
    assert home.run(run)["file_unreadable"] is False
    assert home.bring_back(run).status_code == 200
    assert home.warehouse()[_fact_table(kind)] == before[_fact_table(kind)]


@DAMAGE
@pytest.mark.parametrize("kind", KINDS)
def test_a_lost_file_that_was_never_loaded_is_named(
    home: Household, monkeypatch: pytest.MonkeyPatch, kind: str, how: str
) -> None:
    _fail_once(monkeypatch, promotion_registry, "load_imported_file", RuntimeError("stopped"))
    assert upload(home, kind, source(kind, 1, 2), "lost.csv").status_code == 500
    run = home.client.get("/runs").json()["runs"][0]["run_id"]
    assert home.run(run)["file_unreadable"] is False
    kept, content = _damage(home, "lost.csv", how)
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


@DAMAGE
@pytest.mark.parametrize("kind", KINDS)
def test_a_damaged_file_of_an_earlier_release_never_replaces_its_rows(
    home: Household, kind: str, how: str
) -> None:
    imported(home, kind, source(kind, 1, 2), "lost.csv")
    before = home.warehouse()
    for table in ("imported_file_run", "imported_file_row", "imported_file_kept"):
        home.install.warehouse.execute(f"DROP TABLE {table}")
    home.install.warehouse.execute("DELETE FROM transformation_audit")
    _damage(home, "lost.csv", how)
    home.restart()

    newer = imported(home, kind, source(kind, 3))
    assert home.take_back(newer).status_code == 200
    assert home.warehouse()[_fact_table(kind)] == before[_fact_table(kind)]


@pytest.mark.parametrize(
    ("copy", "intact"),
    [
        (b"a,b\n1,2\n3,4\n", True),
        (b"a,b\n1,2\n,\n\n3,4\n", True),  # Blank rows are not counted at landing either.
        (b"a,b\n1,2\n", False),
        (b"a,b\n", False),
        (b"", False),
    ],
)
def test_a_converted_copy_is_compared_with_the_recorded_rows(
    tmp_path: Path, copy: bytes, intact: bool
) -> None:
    store = FilesystemBlobStore(tmp_path)
    run = SimpleNamespace(
        run_id="r",
        row_count=2,
        sha256="of the upload, not of the copy",
        raw_path="unused",
        manifest_path=store.write_bytes(
            "m.json", json.dumps({"canonical_path": store.write_bytes("c.csv", copy)}).encode()
        ),
    )
    if intact:
        assert kept_file_bytes(store, run) == copy
    else:
        with pytest.raises(ValueError):
            kept_file_bytes(store, run)


def _fact_table(kind: str) -> str:
    return {
        "subscriptions": "fact_subscription_charge",
        "contract_prices": "fact_contract_price",
        "budgets": "fact_budget_target",
        "loans": "fact_loan_repayment",
    }[kind]
