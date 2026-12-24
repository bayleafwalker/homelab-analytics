-- 0018_decision_recording_order: the order in which a decision's follow-ups and
-- lifecycle events were recorded (HLA-K04). Exported outcome revisions replay
-- in this order, so a late-entered or same-time follow-up adds a revision
-- instead of changing one that was already exported. The number counts both
-- tables together, per decision. NULL marks rows written before this
-- migration: they keep the order they were exported in (observation time).
-- Mirrored in the inline bootstrap (sqlite_control_plane_schema.py).

ALTER TABLE decision_follow_ups ADD COLUMN recorded_seq INTEGER;
ALTER TABLE decision_lifecycle_events ADD COLUMN recorded_seq INTEGER;
