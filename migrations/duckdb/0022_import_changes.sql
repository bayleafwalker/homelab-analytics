-- 0022_import_changes: what the current transaction rows leave out, and how far
-- the warehouse and the published tables have followed change_record in the run
-- metadata store. Derived state: both tables can be rebuilt from those records.
CREATE TABLE IF NOT EXISTS import_taken_back (
    run_id VARCHAR PRIMARY KEY
);

CREATE TABLE IF NOT EXISTS import_change_mark (
    step VARCHAR PRIMARY KEY,
    seq BIGINT NOT NULL
);
