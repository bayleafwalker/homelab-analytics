"""A file that was saved but never imported is finished, once, not refused."""

from __future__ import annotations

import threading
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient

from apps.api.app import create_app
from apps.api.unfinished_imports import UnfinishedImports
from packages.domains.finance.pipelines.account_transaction_service import (
    AccountTransactionService,
)
from packages.domains.finance.pipelines.contract_price_service import ContractPriceService
from packages.domains.finance.pipelines.subscription_service import SubscriptionService
from packages.pipelines import promotion_registry
from packages.pipelines.reporting_service import ReportingAccessMode, ReportingService
from packages.pipelines.transformation_service import TransformationService
from packages.pipelines.warehouse_session import (
    MODE_READ_WRITE,
    WarehouseSessionManager,
    WarehouseSessionTransformationService,
)
from packages.storage.duckdb_store import DuckDBStore, WarehouseBusyError
from packages.storage.ingestion_config import IngestionConfigRepository
from packages.storage.run_metadata import RunMetadataRepository
from tests.test_attention_record_api import DuckPublicationStore

FIXTURES = Path(__file__).parent / "fixtures"
UPLOADS = {
    "account": ("/ingest/account-transactions", "account_transactions_valid.csv", None),
    "subscriptions": ("/ingest/configured-csv", "subscriptions_valid.csv", "/upload/subscriptions"),
    "contract_prices": (
        "/ingest/configured-csv",
        "contract_prices_valid.csv",
        "/upload/contract-prices",
    ),
}


class _OneThreadAtATime(WarehouseSessionManager):
    """The app's rule for its warehouse connection, over the install's own store."""

    def __init__(self, install: Install, runs: RunMetadataRepository) -> None:
        super().__init__(
            install.root / "unused.duckdb",
            lambda store, _: TransformationService(store, run_metadata_store=runs),
        )
        self._service = self._build_service(install.warehouse, False)
        self._mode = MODE_READ_WRITE

    def _close_locked(self) -> None:
        """The store outlives the process, and reopening it per request takes long."""


class Install:
    """One install; ``client()`` is a fresh API process over the same storage."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.warehouse = DuckDBStore.memory()
        self.published = DuckPublicationStore()

    def client(self) -> TestClient:
        landing = self.root / "landing"
        runs = RunMetadataRepository(self.root / "runs.db")
        control_plane = IngestionConfigRepository(self.root / "config.db")
        transformation: Any = WarehouseSessionTransformationService(_OneThreadAtATime(self, runs))
        app = create_app(
            AccountTransactionService(landing_root=landing, metadata_repository=runs),
            subscription_service=SubscriptionService(
                landing_root=landing, metadata_repository=runs
            ),
            contract_price_service=ContractPriceService(
                landing_root=landing, metadata_repository=runs
            ),
            config_repository=control_plane,
            transformation_service=transformation,
            reporting_service=ReportingService(
                transformation,
                publication_store=self.published,  # type: ignore[arg-type]
                access_mode=ReportingAccessMode.PUBLISHED,
                control_plane_store=control_plane,
            ),
            enable_unsafe_admin=True,
        )
        return TestClient(app, raise_server_exceptions=False)


def _upload(client: TestClient, kind: str):
    path, fixture, upload_path = UPLOADS[kind]
    return client.post(
        path,
        data={"source_name": "t", **({"upload_path": upload_path} if upload_path else {})},
        files={"file": (fixture, (FIXTURES / fixture).read_bytes(), "text/csv")},
    )


def _run(client: TestClient, run_id: str) -> dict:
    return client.get(f"/runs/{run_id}").json()["run"]


def _fail_once(monkeypatch: pytest.MonkeyPatch, target: type, name: str, error: Exception):
    original = getattr(target, name)
    state = {"failed": False}

    def wrapper(*args, **kwargs):
        if not state["failed"]:
            state["failed"] = True
            raise error
        return original(*args, **kwargs)

    monkeypatch.setattr(target, name, wrapper)


def _facts(install: Install) -> int:
    return install.warehouse.fetchall("SELECT COUNT(*) FROM fact_transaction")[0][0]


@pytest.mark.parametrize("kind", sorted(UPLOADS))
def test_busy_warehouse_keeps_the_run_and_a_repeat_finishes_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, kind: str
) -> None:
    install = Install(tmp_path)
    client = install.client()
    target, loader = (
        (TransformationService, "load_transactions")
        if kind == "account"
        else (promotion_registry, "load_imported_file")
    )
    _fail_once(monkeypatch, target, loader, WarehouseBusyError("warehouse.duckdb", 4, RuntimeError("locked")))

    saved = _upload(client, kind)
    assert saved.status_code == 201, saved.text
    run_id = saved.json()["run"]["run_id"]
    assert _run(client, run_id)["awaiting_reports"] is True
    assert [
        run["run_id"] for run in client.get("/runs").json()["runs"] if run["awaiting_reports"]
    ] == [run_id]

    again = _upload(client, kind)
    assert again.status_code == 201, again.text
    assert again.json()["run"]["run_id"] == run_id
    assert again.json()["promotion"]["facts_loaded"] > 0
    assert _run(client, run_id)["awaiting_reports"] is False
    assert _upload(client, kind).status_code == 409


def test_retry_after_a_restart_finishes_the_original_run_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    install = Install(tmp_path)
    # The process dies between saving and promoting.
    _fail_once(monkeypatch, TransformationService, "load_transactions", RuntimeError("killed"))
    assert _upload(install.client(), "account").status_code == 500

    client = install.client()
    [run] = client.get("/runs").json()["runs"]
    assert run["awaiting_reports"] is True
    responses = []
    threads = [
        threading.Thread(
            target=lambda: responses.append(client.post(f"/runs/{run['run_id']}/retry"))
        )
        for _ in range(2)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert _facts(install) == 2
    assert _run(client, run["run_id"])["awaiting_reports"] is False
    assert any(response.json()["run"]["run_id"] == run["run_id"] for response in responses)
    assert client.get("/reports/monthly-cashflow").json()["rows"][0]["transaction_count"] == 2


def test_a_failed_publish_is_finished_without_loading_twice(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    install = Install(tmp_path)
    client = install.client()
    _fail_once(monkeypatch, DuckPublicationStore, "replace_rows", RuntimeError("publish"))
    assert _upload(client, "account").status_code == 500
    assert _facts(install) == 2

    again = _upload(client, "account")
    assert again.status_code == 201, again.text
    assert _facts(install) == 2
    assert client.get("/reports/monthly-cashflow").json()["rows"][0]["transaction_count"] == 2
    assert _run(client, again.json()["run"]["run_id"])["awaiting_reports"] is False


@pytest.mark.parametrize(
    ("kind", "promotable"),
    [
        ("account_transactions", True),
        ("subscriptions", True),
        ("utility_bills", False),
        (None, False),
        ("configured_csv", False),
    ],
)
def test_only_runs_that_can_be_finished_are_shown_as_waiting(
    kind: str | None, promotable: bool
) -> None:
    imports = UnfinishedImports.__new__(UnfinishedImports)
    imports._load_context = lambda run: (None, None)
    imports._recovery = lambda run, context: {"retry_kind": kind}
    assert imports._promotable(None) is promotable  # type: ignore[arg-type]


@pytest.mark.parametrize("package", ["account", None])
def test_a_configured_upload_by_binding_is_shown_as_waiting(package: str | None) -> None:
    context = SimpleNamespace(
        source_asset_id=None,
        source_system_id="bank",
        dataset_contract_id="contract",
        column_mapping_id="mapping",
    )
    asset = SimpleNamespace(transformation_package_id=package)
    imports = UnfinishedImports.__new__(UnfinishedImports)
    imports._load_context = lambda run: (None, context)
    imports._recovery = lambda run, context: {"retry_kind": "configured_csv"}
    imports._config = SimpleNamespace(find_source_asset_by_binding=lambda **_: asset)
    assert imports._promotable(None) is (package is not None)  # type: ignore[arg-type]


@pytest.mark.parametrize("kind", sorted(UPLOADS))
def test_a_saved_file_that_was_cut_is_not_imported_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, kind: str
) -> None:
    install = Install(tmp_path)
    client = install.client()
    target, loader = (
        (TransformationService, "load_transactions")
        if kind == "account"
        else (promotion_registry, "load_imported_file")
    )
    _fail_once(monkeypatch, target, loader, WarehouseBusyError("w", 4, RuntimeError("locked")))
    run_id = _upload(client, kind).json()["run"]["run_id"]
    stored = tmp_path / "landing" / _run(client, run_id)["raw_path"]
    whole = stored.read_bytes()
    stored.write_bytes(whole[: whole.rindex(b"\n", 0, -1) + 1])

    refused = client.post(f"/runs/{run_id}/retry")
    assert refused.status_code == 409, refused.text
    assert "can't be read" in refused.text
    assert len(client.get("/runs").json()["runs"]) == 1
    assert _run(client, run_id)["awaiting_reports"] is True

    stored.write_bytes(whole)
    assert client.post(f"/runs/{run_id}/retry").status_code < 300
    assert _run(client, run_id)["awaiting_reports"] is False
