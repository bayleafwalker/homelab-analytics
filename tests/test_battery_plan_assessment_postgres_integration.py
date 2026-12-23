"""The deployed shape: published marts and the control plane in Postgres."""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import psycopg
import pytest

from packages.pipelines.reporting_service import ReportingAccessMode, ReportingService
from packages.pipelines.transformation_service import TransformationService
from packages.storage.postgres_ingestion_config import PostgresIngestionConfigRepository
from packages.storage.postgres_reporting import PostgresReportingStore
from tests.postgres_test_support import running_postgres_container
from tests.test_battery_plan_assessment import (
    NOW,
    Household,
    _api,
    _assert_withheld,
    _month,
    _profile,
)

pytestmark = [pytest.mark.integration, pytest.mark.slow]


class PublishedHousehold(Household):
    """The API reads published marts only, as deployed."""

    def __init__(self, root: Path, dsn: str) -> None:
        super().__init__(root)
        self.dsn = dsn
        self.control_plane: Any = PostgresIngestionConfigRepository(dsn)

    def services(self, now: datetime) -> tuple[TransformationService, ReportingService]:
        transformation, _ = super().services(now)
        return transformation, ReportingService(
            transformation,
            publication_store=PostgresReportingStore(self.dsn),
            access_mode=ReportingAccessMode.PUBLISHED,
            control_plane_store=self.control_plane,
        )


def test_published_rows_of_v0_1_9_and_kept_months(tmp_path: Path) -> None:
    with running_postgres_container() as dsn:
        household = PublishedHousehold(tmp_path, dsn)
        household.profile = _profile(decision_months=["2026-01", "2026-02", "2026-03"])
        months = {
            "2026-01": _month("30.0", "2026-01"),
            "2026-03": _month("55.0", "2026-03", skipped=916),
        }
        household.snapshot(months)
        assert household.run()["status"] == "published"

        # What v0.1.9 left in Postgres, read before the first new run.
        with psycopg.connect(dsn) as connection:
            for statement in (
                "UPDATE {}mart_battery_plan_outcome SET estimated_savings_eur = 55,"
                " estimated_net_benefit_eur = 6 WHERE decision_month = '2026-03'",
                "UPDATE {}mart_battery_plan_outcome_values SET value_numeric = 55,"
                " is_missing = false"
                " WHERE decision_month = '2026-03' AND value_role = 'estimate'",
            ):
                schema = connection.execute(
                    "SELECT table_schema FROM information_schema.tables"
                    " WHERE table_name = 'mart_battery_plan_outcome'"
                ).fetchone()
                assert schema is not None
                updated = connection.execute(statement.format(f'"{schema[0]}".'))
                assert updated.rowcount > 0
        payload = _api(household)
        _assert_withheld(payload, "2026-03")
        rows = {row["decision_month"]: row for row in payload["rows"]}
        assert rows["2026-02"]["coverage_pct"] is None
        assert float(rows["2026-01"]["estimated_savings_eur"]) == 30

        later = NOW + timedelta(hours=6)
        assert household.run(later)["retained_months"] == ["2026-01", "2026-02", "2026-03"]
        checks = _api(household)["source_checks"]
        assert [(check["month"], check["state"]) for check in checks] == [
            ("2026-01", "kept"),
            ("2026-02", "kept"),
            ("2026-03", "kept"),
        ]
        assert all(event["source_check"]["state"] == "kept" for event in household.events())
