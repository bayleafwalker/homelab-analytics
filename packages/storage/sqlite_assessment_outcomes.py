"""SQLite control-plane storage for the assessment revision log.

Schema: ``migrations/sqlite/0016_assessment_outcome_revisions.sql`` (mirrored
in ``sqlite_control_plane_schema.py``).
"""

from __future__ import annotations

import sqlite3
from collections.abc import Mapping
from typing import Any

from packages.storage.assessment_outcomes import (
    ASSESSMENT_OUTCOME_COLUMNS,
    AssessmentOutcomeRevision,
)
from packages.storage.decision_ledger import aware_utc, coerce_datetime


def deserialize_assessment_outcome_revision(
    row: Mapping[str, Any] | sqlite3.Row,
) -> AssessmentOutcomeRevision:
    return AssessmentOutcomeRevision(
        event_id=row["event_id"],
        assessment_key=row["assessment_key"],
        period=row["period"],
        revision=int(row["revision"]),
        supersedes=row["supersedes"],
        content_fingerprint=row["content_fingerprint"],
        envelope=row["envelope"],
        recorded_at=coerce_datetime(row["recorded_at"]),
    )


class SQLiteAssessmentOutcomeMixin:
    def _connect(self) -> sqlite3.Connection:
        raise NotImplementedError

    def append_assessment_outcome_revision(self, revision: AssessmentOutcomeRevision) -> bool:
        with self._connect() as connection:
            cursor = connection.execute(
                f"INSERT INTO assessment_outcome_revisions ({ASSESSMENT_OUTCOME_COLUMNS})"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT DO NOTHING",
                (
                    revision.event_id,
                    revision.assessment_key,
                    revision.period,
                    revision.revision,
                    revision.supersedes,
                    revision.content_fingerprint,
                    revision.envelope,
                    aware_utc(revision.recorded_at).isoformat(),
                ),
            )
            connection.commit()
            return cursor.rowcount == 1

    def list_assessment_outcome_revisions(
        self, *, assessment_key: str | None = None
    ) -> list[AssessmentOutcomeRevision]:
        where, params = (
            (" WHERE assessment_key = ?", (assessment_key,)) if assessment_key else ("", ())
        )
        with self._connect() as connection:
            connection.row_factory = sqlite3.Row
            rows = connection.execute(
                f"SELECT {ASSESSMENT_OUTCOME_COLUMNS} FROM assessment_outcome_revisions"
                f"{where} ORDER BY assessment_key, period, revision",
                params,
            ).fetchall()
        return [deserialize_assessment_outcome_revision(row) for row in rows]
