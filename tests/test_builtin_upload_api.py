"""Built-in uploads through ``POST /ingest/configured-csv``, API to marts."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from apps.api.app import create_app
from packages.domains.finance.pipelines.account_transaction_service import (
    AccountTransactionService,
)
from packages.domains.finance.pipelines.contract_price_service import ContractPriceService
from packages.domains.finance.pipelines.subscription_service import SubscriptionService
from packages.pipelines.transformation_service import TransformationService
from packages.storage.duckdb_store import DuckDBStore
from packages.storage.run_metadata import RunMetadataRepository

FIXTURES = Path(__file__).parent / "fixtures"


@dataclass
class Api:
    client: TestClient
    store: DuckDBStore

    def upload(self, dataset: str, content: bytes, file_name: str = "export.csv"):
        return self.client.post(
            "/ingest/configured-csv",
            data={"upload_path": f"/upload/{dataset}", "source_name": "manual-upload"},
            files={"file": (file_name, content, "application/octet-stream")},
        )


@pytest.fixture()
def api(tmp_path: Path) -> Iterator[Api]:
    landing = tmp_path / "landing"
    runs = RunMetadataRepository(tmp_path / "runs.db")
    store = DuckDBStore.memory()
    app = create_app(
        AccountTransactionService(landing_root=landing, metadata_repository=runs),
        transformation_service=TransformationService(store),
        subscription_service=SubscriptionService(landing_root=landing, metadata_repository=runs),
        contract_price_service=ContractPriceService(
            landing_root=landing, metadata_repository=runs
        ),
    )
    yield Api(TestClient(app, raise_server_exceptions=False), store)
    store.close()


@pytest.mark.parametrize(
    ("dataset", "fixture", "fact_table", "mart"),
    [
        ("budgets", "budgets_valid.csv", "fact_budget_target", "mart_budget_variance"),
        (
            "loan-repayments",
            "loan_repayments_valid.csv",
            "fact_loan_repayment",
            "mart_loan_overview",
        ),
    ],
)
def test_budget_and_loan_uploads_reach_the_marts(
    api: Api, dataset: str, fixture: str, fact_table: str, mart: str
) -> None:
    content = (FIXTURES / fixture).read_bytes()
    expected_rows = len(content.strip().splitlines()) - 1

    response = api.upload(dataset, content)

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["run"]["dataset_name"] == dataset.replace("-", "_")
    assert body["run"]["source_name"] == "manual-upload"
    assert body["promotion"]["facts_loaded"] == expected_rows
    assert mart in body["promotion"]["marts_refreshed"]
    assert api.store.fetchall(f"SELECT COUNT(*) FROM {fact_table}") == [(expected_rows,)]
    assert api.store.fetchall(f"SELECT COUNT(*) FROM {mart}")[0][0] > 0

    detail = api.client.get(f"/runs/{body['run']['run_id']}").json()["run"]
    assert detail["recovery"]["retry_supported"] is True
    assert detail["recovery"]["retry_kind"] == dataset.replace("-", "_")


@pytest.mark.parametrize("dataset", ["budgets", "loan-repayments"])
def test_invalid_budget_and_loan_uploads_are_rejected_with_issues(api: Api, dataset: str) -> None:
    response = api.upload(dataset, b"wrong,columns\n1,2\n")

    assert response.status_code == 400
    run = response.json()["run"]
    assert run["status"] == "rejected"
    assert run["issues"]
