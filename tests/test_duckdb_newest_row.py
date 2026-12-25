"""The newest row is found after the rows above it were deleted or lowered.

DuckDB's row group pruner gets this wrong (duckdb#29331). ``DuckDBStore`` turns
it off; without that, "lowered" fails on 2.0.0 and both fail on 1.5.1.
"""

from __future__ import annotations

import pytest

from packages.storage.duckdb_store import DuckDBStore


@pytest.mark.parametrize(
    "change",
    [
        pytest.param("DELETE FROM t WHERE k > 65000", id="deleted"),
        pytest.param("UPDATE t SET k = 0 WHERE k > 65000", id="lowered"),
    ],
)
def test_the_newest_row_is_found_after_newer_ones_are_gone(change: str) -> None:
    store = DuckDBStore.memory()
    # More than one row group of 122,880 rows.
    store.execute("CREATE TABLE t AS SELECT i AS k FROM range(130000) r(i)")
    store.execute(change)
    assert store.fetchall("SELECT k FROM t ORDER BY k DESC LIMIT 1") == [(65000,)]
