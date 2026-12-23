-- 0027_assessment_source_checks: months whose source could not be read at the
-- latest unattended assessment (HLA-K04). state is 'kept' (the published result
-- stays) or 'waiting' (nothing is published yet). since survives restarts, so a
-- wait has an end. Current state only: rows are replaced on every check and are
-- never part of an exported event.
-- Postgres port of sqlite migration 0017_assessment_source_checks.

CREATE TABLE IF NOT EXISTS assessment_source_checks (
    assessment_key TEXT NOT NULL,
    period TEXT NOT NULL,
    state TEXT NOT NULL,
    reason_codes TEXT NOT NULL,
    since TIMESTAMPTZ NOT NULL,
    assessed_at TEXT,
    source_last_period_end TEXT,
    checked_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (assessment_key, period)
);
