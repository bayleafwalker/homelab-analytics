"""Open attention items: one order for every read, and the readers that quote it."""

from __future__ import annotations

import json
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from apps.api.app import create_app
from apps.api.routes.assistant_routes import _build_operations_answer
from packages.domains.finance.pipelines.account_transaction_service import (
    AccountTransactionService,
)
from packages.domains.overview.pipelines.attention_priority import (
    attention_priority,
    order_attention_items,
)
from packages.domains.overview.pipelines.overview_models import (
    MART_OPEN_ATTENTION_ITEMS_COLUMNS,
)
from packages.pipelines.reporting_service import ReportingAccessMode, ReportingService
from packages.pipelines.reporting_snapshots import SNAPSHOT_TABLE
from packages.pipelines.transformation_service import TransformationService
from packages.storage.duckdb_store import DuckDBStore
from packages.storage.run_metadata import RunMetadataRepository
from tests.test_attention_record_api import DuckPublicationStore

TABLE = "mart_open_attention_items"


def _item(item_id: str, severity: Any, title: str, **extra: Any) -> dict[str, Any]:
    return {
        "item_id": item_id, "item_type": "anomaly", "title": title, "detail": "d",
        "severity": severity, "source_domain": "finance", **extra,
    }


# Fullwidth A sorts before the emoji by code point and after it by UTF-16
# unit. "dup" repeats an ID, once with every other column equal as well.
EXPECTED = [
    _item("z", 3, "Zeta"),
    _item("r", 3, "Alpha", item_type="contract_review", source_domain="utilities"),
    _item("dup", 2, "Same"),
    _item("dup", 2, "Same"),
    _item("dup", 2, "Same", detail="e"),
    _item("e", 2, "Same"),
    _item("fw", 2, "\uff21"),
    _item("em", 2, "\U0001f600"),
    _item("low", 1, "Aardvark"),
    _item("neg", -1, "Bogus"),
    _item("odd", 99, "Odd"),
]


def _shuffled() -> list[dict[str, Any]]:
    return [dict(row) for row in (*EXPECTED[::-2], *EXPECTED[-2::-2])]


def _reporting(mode: ReportingAccessMode) -> tuple[TransformationService, ReportingService]:
    warehouse = TransformationService(DuckDBStore.memory())
    if mode == ReportingAccessMode.WAREHOUSE:
        warehouse.store.insert_rows(TABLE, _shuffled())
        return warehouse, ReportingService(warehouse, access_mode=mode)
    published = DuckPublicationStore()
    published.replace_rows(TABLE, MART_OPEN_ATTENTION_ITEMS_COLUMNS, _shuffled())
    return warehouse, ReportingService(warehouse, publication_store=published, access_mode=mode)


def _client(tmp_path: Path, ts: TransformationService, rs: ReportingService) -> TestClient:
    service = AccountTransactionService(
        landing_root=tmp_path / "landing",
        metadata_repository=RunMetadataRepository(tmp_path / "runs.db"),
    )
    return TestClient(create_app(
        service, transformation_service=ts, reporting_service=rs, enable_unsafe_admin=True,
    ))


@pytest.mark.parametrize("mode", [ReportingAccessMode.WAREHOUSE, ReportingAccessMode.PUBLISHED])
def test_current_reads_are_ranked_and_lose_no_row(
    tmp_path: Path, mode: ReportingAccessMode
) -> None:
    ts, rs = _reporting(mode)
    assert rs.get_open_attention_items() == EXPECTED
    body = _client(tmp_path, ts, rs).get("/reports/attention-items").json()
    assert body == {
        "rows": EXPECTED, "as_of": None, "as_of_status": "current", "snapshot": None,
    }


def test_past_month_is_ranked_and_the_saved_snapshot_is_untouched(tmp_path: Path) -> None:
    ts, rs = _reporting(ReportingAccessMode.WAREHOUSE)
    ts.load_transactions(
        [{
            "booked_at": "2026-04-03T08:00:00+00:00", "account_id": "synthetic",
            "counterparty_name": "Synthetic", "amount": "10.00", "currency": "EUR",
            "description": "synthetic",
        }],
        run_id="run-apr",
    )
    ts.refresh_publications(["mart_monthly_cashflow"])
    assert TABLE in rs.capture_publication_snapshots(
        [TABLE], run_id="run-apr", captured_at=datetime(2026, 5, 1, tzinfo=UTC)
    )
    # An old snapshot may lack a usable severity or hold the number as text.
    saved = [
        {**_item("none", None, "None")}, {**_item("text", "3", "Zz text")},
        {**_item("word", "high", "Word")}, *_shuffled(),
    ]
    ts.store.execute(
        f"UPDATE {SNAPSHOT_TABLE} SET rows_json = ? WHERE publication_key = ?",
        [json.dumps(saved), TABLE],
    )

    def stored() -> Any:
        return ts.store.fetchall(
            f"SELECT rows_json FROM {SNAPSHOT_TABLE} WHERE publication_key = '{TABLE}'"
        )

    before = stored()
    client = _client(tmp_path, ts, rs)
    body = client.get("/reports/attention-items", params={"as_of": "2026-04"}).json()

    known = [row for row in EXPECTED if row["severity"] in (1, 2, 3)]
    unknown = [EXPECTED[-2], _item("none", None, "None"), EXPECTED[-1], _item("word", None, "Word")]
    assert body["rows"] == [
        known[0], _item("text", 3, "Zz text"), *known[1:], *unknown,
    ]
    assert body["as_of_status"] == "snapshot"
    assert body["snapshot"]["incompatible_columns"] == ["severity"]
    assert stored() == before

    missing = client.get("/reports/attention-items", params={"as_of": "2025-01"}).json()
    assert missing == {
        "rows": [], "as_of": "2025-01", "as_of_status": "no_history", "snapshot": None,
    }


def test_order_does_not_depend_on_input_order_or_change_rows() -> None:
    rows = _shuffled()
    originals = [dict(row) for row in rows]
    assert order_attention_items(rows) == order_attention_items(rows[::-1]) == EXPECTED
    assert rows == originals
    assert Counter(map(str, rows)) == Counter(map(str, EXPECTED))
    for unknown in (None, "", "high", "NaN", "sNaN", 0, 4, 2.5, True, float("inf")):
        assert attention_priority(unknown) is None, unknown


def test_assistant_names_the_first_evidence_row_and_a_real_priority() -> None:
    def answer(rows: list[dict[str, Any]]) -> Any:
        ts = TransformationService(DuckDBStore.memory())
        if rows:
            ts.store.insert_rows(TABLE, rows)
        return _build_operations_answer(ReportingService(ts), {}, lambda value: value)

    ranked = answer(_shuffled())
    assert ranked.evidence["open_attention_items"] == EXPECTED[:3]
    assert "11 open attention items; the highest-severity item is Zeta (severity 3)" in ranked.answer
    unknown = answer([_item("odd", 99, "Odd")])
    assert "Odd (severity unknown)" in unknown.answer


def test_domain_card_picks_the_same_item_the_queue_shows_first(tmp_path: Path) -> None:
    ts = TransformationService(DuckDBStore.memory())
    # Titles and IDs tie-break in opposite directions.
    ts.store.insert_rows(TABLE, [_item("a", 2, "Second"), _item("b", 2, "First")])
    client = _client(tmp_path, ts, ReportingService(ts))
    first = client.get("/reports/attention-items").json()["rows"][0]
    cards = {c["domain_key"]: c for c in client.get("/reports/domain-cards").json()["cards"]}
    assert first["item_id"] == cards["finance"]["attention"]["key"] == "b"
