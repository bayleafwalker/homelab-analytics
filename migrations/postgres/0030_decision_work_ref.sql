-- 0030_decision_work_ref: the owner's own reference to the work a decision
-- belongs to (HLA-K04), for example an issue. Never derived; NULL means the
-- owner gave none.
-- Postgres port of sqlite migration 0021_decision_work_ref.

ALTER TABLE decision_records ADD COLUMN IF NOT EXISTS work_ref TEXT;
