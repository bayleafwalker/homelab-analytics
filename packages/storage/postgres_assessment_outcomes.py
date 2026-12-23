"""Postgres control-plane storage for the assessment revision log.

Mirrors ``SQLiteAssessmentOutcomeMixin``; the schema lands via
``migrations/postgres/0026_assessment_outcome_revisions.sql``.
"""

from __future__ import annotations

from psycopg.rows import dict_row

from packages.storage.assessment_outcomes import (
    ASSESSMENT_OUTCOME_COLUMNS,
    AssessmentOutcomeRevision,
)
from packages.storage.decision_ledger import aware_utc
from packages.storage.sqlite_assessment_outcomes import (
    deserialize_assessment_outcome_revision,
)


class PostgresAssessmentOutcomeMixin:
    def _connect(self, *, row_factory=None):
        raise NotImplementedError

    def append_assessment_outcome_revision(self, revision: AssessmentOutcomeRevision) -> bool:
        with self._connect() as connection:
            cursor = connection.execute(
                f"INSERT INTO assessment_outcome_revisions ({ASSESSMENT_OUTCOME_COLUMNS})"
                " VALUES (%s, %s, %s, %s, %s, %s, %s, %s) ON CONFLICT DO NOTHING",
                (
                    revision.event_id,
                    revision.assessment_key,
                    revision.period,
                    revision.revision,
                    revision.supersedes,
                    revision.content_fingerprint,
                    revision.envelope,
                    aware_utc(revision.recorded_at),
                ),
            )
            connection.commit()
            return cursor.rowcount == 1

    def list_assessment_outcome_revisions(
        self, *, assessment_key: str | None = None
    ) -> list[AssessmentOutcomeRevision]:
        where, params = (
            (" WHERE assessment_key = %s", (assessment_key,)) if assessment_key else ("", ())
        )
        with self._connect(row_factory=dict_row) as connection:
            rows = connection.execute(
                f"SELECT {ASSESSMENT_OUTCOME_COLUMNS} FROM assessment_outcome_revisions"
                f"{where} ORDER BY assessment_key, period, revision",
                params,
            ).fetchall()
        return [deserialize_assessment_outcome_revision(row) for row in rows]
