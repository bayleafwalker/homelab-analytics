"""Which snapshot a past month shows once imports are taken back or returned.

A month's snapshot is what the household saw while that month was the newest.
Taking imports back changes which month that is, so months are captured again
while files are out. Every capture is therefore kept, together with the imports
that counted at the time, and what is shown follows from the imports in force
alone, not from the order in which they were taken back and returned.
"""

from __future__ import annotations

import json
from collections.abc import Collection
from typing import Any

from packages.domains.finance.pipelines.transaction_models import (
    IMPORT_TAKEN_BACK_TABLE,
    INGEST_BATCH_TABLE,
    TRANSACTION_OBSERVATION_TABLE,
)
from packages.pipelines.imported_files import RUN_TABLE

SNAPSHOT_CAPTURE_TABLE = "reporting_publication_snapshot_capture"

Row = dict[str, Any]


class SnapshotHistory:
    """Every capture ever shown, in the warehouse. Rows are only added."""

    def __init__(self, store: Any, columns: list[tuple[str, str]], kept_in: tuple[str, ...]) -> None:
        self._store = store
        self._names = [name for name, _ in columns]
        self._kept_in = kept_in
        store.ensure_table(
            SNAPSHOT_CAPTURE_TABLE,
            [
                *columns,
                # Run ids as JSON. NULL: captured by a release that did not note them.
                ("in_force", "VARCHAR"),
                ("taken_back", "VARCHAR"),
            ],
        )

    def keep_unknown(self) -> None:
        """Keep what earlier releases captured."""
        names = ", ".join(self._names)
        for table in self._kept_in:
            if self._store.fetchall(
                "SELECT 1 FROM information_schema.tables WHERE table_name = ?", [table]
            ):
                self._store.execute(
                    f"INSERT INTO {SNAPSHOT_CAPTURE_TABLE} ({names}) SELECT {names} FROM {table} t "
                    f"WHERE NOT EXISTS (SELECT 1 FROM {SNAPSHOT_CAPTURE_TABLE} c "
                    "WHERE (c.publication_key, c.reference_month, c.captured_at) = "
                    "(t.publication_key, t.reference_month, t.captured_at))"
                )

    def keep(self, rows: list[Row]) -> None:
        """Keep captures read elsewhere that this warehouse has never seen."""
        names = ", ".join(self._names)
        values = ", ".join("?" for _ in self._names)
        for row in rows:
            self._store.execute(
                f"INSERT INTO {SNAPSHOT_CAPTURE_TABLE} ({names}) SELECT {values} "
                f"WHERE NOT EXISTS (SELECT 1 FROM {SNAPSHOT_CAPTURE_TABLE} "
                "WHERE publication_key = ? AND reference_month = ? AND captured_at = ?)",
                [row.get(name) for name in self._names]
                + [row["publication_key"], row["reference_month"], row["captured_at"]],
            )

    def note_state(self, publication_key: str, reference_month: str, captured_at: str) -> None:
        """Note which imports counted when this capture was made, now."""
        in_force = [run_id for run_id, _ in _loaded_runs(self._store, taken_back=False)]
        taken_back = [run_id for run_id, _ in _loaded_runs(self._store, taken_back=True)]
        self._store.execute(
            f"UPDATE {SNAPSHOT_CAPTURE_TABLE} SET in_force = ?, taken_back = ? "
            "WHERE publication_key = ? AND reference_month = ? AND captured_at = ?",
            [
                json.dumps(sorted(in_force)),
                json.dumps(sorted(taken_back)),
                publication_key,
                reference_month,
                captured_at,
            ],
        )

    def shown(self, newest_month: str | None) -> list[Row]:
        """The capture each publication shows for each month up to the newest."""
        states = _states_by_month(_loaded_runs(self._store, taken_back=False))
        in_force = {run_id for run_ids in states.values() for state in run_ids for run_id in state}
        captures: dict[tuple[str, str], list[Row]] = {}
        for row in self._store.fetchall_dicts(
            f"SELECT * FROM {SNAPSHOT_CAPTURE_TABLE} WHERE reference_month <= ? "
            "ORDER BY captured_at",
            [newest_month or ""],
        ):
            captures.setdefault((row["publication_key"], row["reference_month"]), []).append(row)
        chosen = (
            _choose(rows, states.get(month, []), in_force)
            for (_, month), rows in sorted(captures.items())
        )
        return [{name: row[name] for name in self._names} for row in chosen if row is not None]


def counted_then(
    store: Any, publication_key: str, reference_month: str, captured_at: str
) -> list[str]:
    """The imports noted for one capture; empty if none were noted."""
    if not store.fetchall(
        "SELECT 1 FROM information_schema.tables WHERE table_name = ?", [SNAPSHOT_CAPTURE_TABLE]
    ):
        return []
    found = store.fetchall(
        f"SELECT in_force FROM {SNAPSHOT_CAPTURE_TABLE} WHERE publication_key = ? "
        "AND reference_month = ? AND captured_at = ? AND in_force IS NOT NULL",
        [publication_key, reference_month, captured_at],
    )
    return json.loads(found[0][0]) if found else []


def _loaded_runs(store: Any, *, taken_back: bool) -> list[tuple[str, str | None]]:
    """(run id, newest booking month) in the order the files were loaded."""
    return [
        (str(run_id), month)
        for run_id, month in store.fetchall(
            f"""
            SELECT run_id, max(month)
            FROM (
                SELECT b.run_id, b.landed_at, strftime(ob.booked_at, '%Y-%m') AS month
                FROM {INGEST_BATCH_TABLE} b
                LEFT JOIN {TRANSACTION_OBSERVATION_TABLE} ob USING (batch_id)
                UNION ALL
                SELECT run_id, landed_at::TIMESTAMPTZ, NULL FROM {RUN_TABLE}
            )
            WHERE run_id IS NOT NULL
              AND (run_id IN (SELECT run_id FROM {IMPORT_TAKEN_BACK_TABLE})) = ?
            GROUP BY run_id ORDER BY min(landed_at), run_id
            """,
            [taken_back],
        )
    ]


def _states_by_month(runs: list[tuple[str, str | None]]) -> dict[str, list[list[str]]]:
    """For each month, the imports there were while it was the newest, last first.

    As in an install that only ever loaded these files, in this order.
    """
    states: dict[str, list[list[str]]] = {}
    so_far: list[str] = []
    newest = ""
    for run_id, month in runs:
        so_far = [*so_far, run_id]
        newest = max(newest, month or "")
        if newest:
            states.setdefault(newest, []).insert(0, so_far)
    return states


def _choose(rows: list[Row], states: list[list[str]], in_force: Collection[str]) -> Row | None:
    """``rows`` are one publication's captures of one month, oldest first."""

    def out(row: Row) -> set[str]:
        """Imports that count now and were taken back at the time."""
        return set(json.loads(row["taken_back"] or "[]")) & set(in_force)

    undisturbed = [row for row in rows if not out(row)]
    for state in states:
        same = [row for row in rows if row["in_force"] == json.dumps(sorted(state))]
        same = [row for row in same if not out(row)] or same
        # An earlier release noted only the import that was loaded last.
        same = same or [
            row for row in rows if row["in_force"] is None and row["run_id"] == state[-1]
        ]
        if same:
            return same[-1]
    if undisturbed:
        return undisturbed[-1]
    # Seen only while files were out: not shown unless the month was ever the newest.
    return rows[-1] if states else None
