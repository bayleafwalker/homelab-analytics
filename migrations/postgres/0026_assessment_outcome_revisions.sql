-- 0026_assessment_outcome_revisions: append-only log of published assessments (HLA-K04).
-- The assessment marts are rebuilt in place and hold only the newest result;
-- each distinct published result is kept here so a correction can name the
-- event it supersedes. An assessment is not a decision: there is no reference
-- to decision_records. Results published before this migration were not kept
-- and cannot be reconstructed. Rows are never updated.
-- Postgres port of sqlite migration 0016_assessment_outcome_revisions.

CREATE TABLE IF NOT EXISTS assessment_outcome_revisions (
    event_id TEXT PRIMARY KEY,
    assessment_key TEXT NOT NULL,
    period TEXT NOT NULL,
    revision INTEGER NOT NULL,
    supersedes TEXT,
    content_fingerprint TEXT NOT NULL,
    envelope TEXT NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL,
    UNIQUE (assessment_key, period, revision)
);
