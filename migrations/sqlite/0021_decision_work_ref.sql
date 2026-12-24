-- 0021_decision_work_ref: the owner's own reference to the work a decision
-- belongs to (HLA-K04), for example an issue. Never derived; NULL means the
-- owner gave none.
-- Mirrored in the inline bootstrap (sqlite_control_plane_schema.py).

ALTER TABLE decision_records ADD COLUMN work_ref TEXT;
