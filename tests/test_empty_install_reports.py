"""An install with nothing uploaded answers "not published", never a bare failure.

Published mode (the postgres deployment) has no table for a relation until the
first upload that fills it. The web shows that as an empty page; a table that
was published before and is gone must stay an error.
"""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from apps.api.app import create_app
from packages.domains.finance.pipelines.account_transaction_service import (
    AccountTransactionService,
)
from packages.pipelines.reporting_service import ReportingAccessMode, ReportingService
from packages.pipelines.transformation_service import TransformationService
from packages.storage.duckdb_store import DuckDBStore
from packages.storage.ingestion_config import IngestionConfigRepository
from packages.storage.run_metadata import RunMetadataRepository
from tests.test_attention_record_api import DuckPublicationStore

RELATION = "mart_monthly_cashflow"
# Features this app does not switch on, and the heatmap, which has its own
# "not published yet" answer and is an optional panel in the web.
OWN_ANSWER = {"/api/agent/manifest", "/api/ha/policies/authority", "/reports/spend-heatmap"}


def _client(tmp_path: Path) -> tuple[TestClient, ReportingService, DuckPublicationStore]:
    transformation = TransformationService(DuckDBStore.memory())
    published = DuckPublicationStore()
    control_plane = IngestionConfigRepository(tmp_path / "config.db")
    reporting = ReportingService(
        transformation,
        publication_store=published,  # type: ignore[arg-type]
        access_mode=ReportingAccessMode.PUBLISHED,
        control_plane_store=control_plane,
    )
    app = create_app(
        AccountTransactionService(
            landing_root=tmp_path / "landing",
            metadata_repository=RunMetadataRepository(tmp_path / "runs.db"),
        ),
        config_repository=control_plane,
        transformation_service=transformation,
        reporting_service=reporting,
        enable_unsafe_admin=True,
    )
    return TestClient(app, raise_server_exceptions=False), reporting, published


def _report_paths(client: TestClient) -> list[str]:
    return sorted(
        route.path  # type: ignore[attr-defined]
        for route in client.app.routes  # type: ignore[attr-defined]
        if "GET" in getattr(route, "methods", ())
        and route.path.startswith(("/reports/", "/api/"))  # type: ignore[attr-defined]
        and "{" not in route.path  # type: ignore[attr-defined]
    )


def test_every_report_on_an_empty_install_is_empty_or_not_published(tmp_path: Path) -> None:
    client, _, _ = _client(tmp_path)
    unexplained = {}
    not_published = 0
    for path in _report_paths(client):
        if path in OWN_ANSWER:
            continue
        response = client.get(path)
        if response.status_code >= 500:
            unexplained[path] = response.status_code
        elif response.status_code == 404:
            if response.json().get("code") == "publication_not_published":
                not_published += 1
            else:
                unexplained[path] = response.json()
    assert unexplained == {}
    assert not_published > 10


def test_a_publication_that_went_missing_is_an_error_not_an_empty_state(
    tmp_path: Path,
) -> None:
    client, reporting, published = _client(tmp_path)
    before = client.get("/reports/monthly-cashflow")
    assert before.status_code == 404
    assert before.json() == {
        "error": f"Published reporting relation is unavailable: {RELATION}",
        "code": "publication_not_published",
        "publication": RELATION,
    }

    reporting.publish_publications([RELATION])
    assert client.get("/reports/monthly-cashflow").status_code == 200

    published.store.execute(f"DROP TABLE {RELATION}")
    after = client.get("/reports/monthly-cashflow")
    assert after.status_code == 503
    assert after.json()["code"] == "publication_missing"
