"""What the Review page reads is there after one account import."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

from fastapi.testclient import TestClient

from packages.domains.finance.pipelines.category_seed import SYSTEM_CATEGORY_IDS
from tests.test_saved_uploads import Install, _upload


def _import_account(client: TestClient) -> None:
    day = (datetime.now(UTC).date() - timedelta(days=5)).isoformat()
    content = (
        "booked_at,account_id,counterparty_name,amount,currency,description\n"
        f"{day},current,Example Grocer,-120.00,EUR,food\n"
        f"{day},current,Example Cinema,-30.00,EUR,film\n"
    ).encode()
    response = client.post(
        "/ingest/account-transactions",
        data={"source_name": "t"},
        files={"file": ("account.csv", content, "text/csv")},
    )
    assert response.status_code == 201, response.text


def _spend(client: TestClient) -> dict[str, str | None]:
    response = client.get("/reports/spend-by-category-monthly")
    assert response.status_code == 200, response.text
    return {row["counterparty_name"]: row["category"] for row in response.json()["rows"]}


def test_one_account_import_offers_the_system_categories(tmp_path: Path) -> None:
    client = Install(tmp_path).client()
    _import_account(client)

    response = client.get("/reports/current-dimensions/dim_category")

    assert response.status_code == 200, response.text
    assert {row["category_id"] for row in response.json()["rows"]} == SYSTEM_CATEGORY_IDS
    assert len(SYSTEM_CATEGORY_IDS) == 11


def test_a_saved_category_changes_spending_at_once_and_can_be_taken_back(tmp_path: Path) -> None:
    client = Install(tmp_path).client()
    _import_account(client)
    assert _spend(client) == {"Example Grocer": None, "Example Cinema": None}

    saved = client.put("/categories/overrides/Example Grocer", params={"category": "groceries"})

    assert saved.status_code == 200, saved.text
    assert _spend(client) == {"Example Grocer": "groceries", "Example Cinema": None}

    removed = client.delete("/categories/overrides/Example Grocer")

    assert removed.status_code == 200, removed.text
    assert _spend(client) == {"Example Grocer": None, "Example Cinema": None}


def test_a_category_rule_applies_at_once_and_can_be_removed(tmp_path: Path) -> None:
    client = Install(tmp_path).client()
    _import_account(client)

    client.post(
        "/categories/rules",
        params={"rule_id": "films", "pattern": "cinema", "category": "entertainment"},
    )
    assert _spend(client)["Example Cinema"] == "entertainment"

    client.delete("/categories/rules/films")
    assert _spend(client)["Example Cinema"] is None


def test_review_rows_carry_reason_name_and_amount(tmp_path: Path) -> None:
    client = Install(tmp_path).client()
    _import_account(client)
    assert _upload(client, "subscriptions").status_code == 201

    anomalies = client.get("/reports/transaction-anomalies").json()["rows"]
    upcoming = client.get("/reports/upcoming-fixed-costs").json()["rows"]

    assert anomalies and all(row["anomaly_reason"] for row in anomalies)
    assert upcoming and all(row["contract_name"] and row["expected_amount"] for row in upcoming)


def test_a_later_import_updates_what_a_saved_category_published(tmp_path: Path) -> None:
    install = Install(tmp_path)
    client = install.client()
    _import_account(client)
    client.put("/categories/overrides/Example Grocer", params={"category": "groceries"})

    day = (datetime.now(UTC).date() - timedelta(days=4)).isoformat()
    more = (
        "booked_at,account_id,counterparty_name,amount,currency,description\n"
        f"{day},current,Example Grocer,-500.00,EUR,more food\n"
    ).encode()
    response = client.post(
        "/ingest/account-transactions",
        data={"source_name": "t"},
        files={"file": ("more.csv", more, "text/csv")},
    )
    assert response.status_code == 201, response.text

    for relation in (
        "mart_household_cost_model",
        "mart_cost_trend_12m",
        "mart_affordability_ratios",
    ):
        query = f"SELECT * FROM {relation} ORDER BY ALL"
        assert install.published.store.fetchall(query) == install.warehouse.fetchall(query), relation
