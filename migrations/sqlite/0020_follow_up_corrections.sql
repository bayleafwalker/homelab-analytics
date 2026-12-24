-- 0020_follow_up_corrections: a retried follow-up is stored once, and a
-- correction names the follow-up it replaces (HLA-K04). dedupe_key is a digest
-- of the submitted content and the actor; corrects_follow_up_id is unique, so a
-- follow-up has at most one correction (which can itself be corrected). NULL in
-- both for rows written before this migration.
-- Mirrored in the inline bootstrap (sqlite_control_plane_schema.py).

ALTER TABLE decision_follow_ups ADD COLUMN dedupe_key TEXT;
ALTER TABLE decision_follow_ups ADD COLUMN corrects_follow_up_id TEXT;
CREATE UNIQUE INDEX IF NOT EXISTS idx_decision_follow_ups_dedupe
    ON decision_follow_ups (decision_id, dedupe_key);
CREATE UNIQUE INDEX IF NOT EXISTS idx_decision_follow_ups_corrects
    ON decision_follow_ups (corrects_follow_up_id);
