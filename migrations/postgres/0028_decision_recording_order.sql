-- 0028_decision_recording_order: the order in which a decision's follow-ups and
-- lifecycle events were recorded (HLA-K04). Exported outcome revisions replay
-- in this order, so a late-entered or same-time follow-up adds a revision
-- instead of changing one that was already exported. One sequence numbers both
-- tables; writers lock the decision row, so per decision the numbers follow
-- commit order. NULL marks rows written before this migration: they keep the
-- order they were exported in (observation time). The default is set after the
-- column is added, so existing rows stay NULL.
-- Postgres port of sqlite migration 0018_decision_recording_order.

CREATE SEQUENCE IF NOT EXISTS decision_recorded_seq;
ALTER TABLE decision_follow_ups ADD COLUMN IF NOT EXISTS recorded_seq BIGINT;
ALTER TABLE decision_follow_ups
    ALTER COLUMN recorded_seq SET DEFAULT nextval('decision_recorded_seq');
ALTER TABLE decision_lifecycle_events ADD COLUMN IF NOT EXISTS recorded_seq BIGINT;
ALTER TABLE decision_lifecycle_events
    ALTER COLUMN recorded_seq SET DEFAULT nextval('decision_recorded_seq');
