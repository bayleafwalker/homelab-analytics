"""Postgres control-plane storage for the assessment revision log.

Mirrors ``SQLiteAssessmentOutcomeMixin``; the schema lands via
``migrations/postgres/0026_assessment_outcome_revisions.sql`` and
``0027_assessment_source_checks.sql``.
"""

from __future__ import annotations

import json
from collections.abc import Sequence

from psycopg.rows import dict_row

from packages.storage.assessment_outcomes import (
    ASSESSMENT_OUTCOME_COLUMNS,
    ASSESSMENT_SOURCE_CHECK_COLUMNS,
    AssessmentOutcomeRevision,
    AssessmentSourceCheck,
)
from packages.storage.decision_ledger import aware_utc
from packages.storage.sqlite_assessment_outcomes import (
    deserialize_assessment_outcome_revision,
    deserialize_assessment_source_check,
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

    def replace_assessment_source_checks(
        self, assessment_key: str, checks: Sequence[AssessmentSourceCheck]
    ) -> None:
        with self._connect() as connection:
            connection.execute(
                "DELETE FROM assessment_source_checks WHERE assessment_key = %s",
                (assessment_key,),
            )
            for check in checks:
                connection.execute(
                    f"INSERT INTO assessment_source_checks ({ASSESSMENT_SOURCE_CHECK_COLUMNS})"
                    " VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                    (
                        assessment_key,
                        check.period,
                        check.state,
                        json.dumps(list(check.reason_codes)),
                        aware_utc(check.since),
                        check.assessed_at,
                        check.source_last_period_end,
                        aware_utc(check.checked_at),
                    ),
                )
            connection.commit()

    def list_assessment_source_checks(
        self, *, assessment_key: str | None = None
    ) -> list[AssessmentSourceCheck]:
        where, params = (
            (" WHERE assessment_key = %s", (assessment_key,)) if assessment_key else ("", ())
        )
        with self._connect(row_factory=dict_row) as connection:
            rows = connection.execute(
                f"SELECT {ASSESSMENT_SOURCE_CHECK_COLUMNS} FROM assessment_source_checks"
                f"{where} ORDER BY assessment_key, period",
                params,
            ).fetchall()
        return [deserialize_assessment_source_check(row) for row in rows]
