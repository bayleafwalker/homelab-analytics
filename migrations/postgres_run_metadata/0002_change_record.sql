-- 0002_change_record: what people changed, one row per change
-- Append only. The newest record of a target is its state. An import without
-- records counts, so imports made by earlier releases need no backfill.

CREATE TABLE IF NOT EXISTS change_record (
    seq BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    recorded_at TIMESTAMPTZ NOT NULL,
    actor TEXT NOT NULL,
    reason TEXT,
    request_id TEXT NOT NULL,
    group_id TEXT NOT NULL,
    target_kind TEXT NOT NULL,
    target_id TEXT NOT NULL,
    value TEXT NOT NULL,
    prior_seq BIGINT NOT NULL,
    UNIQUE (target_kind, target_id, prior_seq),
    UNIQUE (request_id, target_kind, target_id)
);
