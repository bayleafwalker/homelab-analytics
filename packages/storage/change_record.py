"""What people changed, one row per change; rows are only ever added.

A target (an import, by its run id) has the state its newest record holds. A
target without records is as the release found it: an import counts. A change is
taken back by another record, never by removing one.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

#: (sql, parameters) -> cursor, inside a transaction that holds the write lock.
Execute = Callable[[str, tuple[Any, ...]], Any]

SQLITE_DDL = """
CREATE TABLE IF NOT EXISTS change_record (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    recorded_at TEXT NOT NULL,
    actor TEXT NOT NULL,
    reason TEXT,
    request_id TEXT NOT NULL,
    group_id TEXT NOT NULL,
    target_kind TEXT NOT NULL,
    target_id TEXT NOT NULL,
    value TEXT NOT NULL,
    prior_seq INTEGER NOT NULL,
    UNIQUE (target_kind, target_id, prior_seq),
    UNIQUE (request_id, target_kind, target_id)
);
"""
_COLUMNS = (
    "seq, recorded_at, actor, reason, request_id, group_id, "
    "target_kind, target_id, value, prior_seq"
)


class ChangeConflict(Exception):
    """Somebody else changed the target first; ``current`` is what it is now."""

    def __init__(self, current: ChangeRecord | None) -> None:
        super().__init__("This was already changed.")
        self.current = current


@dataclass(frozen=True)
class ChangeRecord:
    seq: int
    recorded_at: datetime
    actor: str
    reason: str | None
    request_id: str
    group_id: str
    target_kind: str
    target_id: str
    value: dict[str, Any] | None
    prior_seq: int


@dataclass(frozen=True)
class ChangeRequest:
    target_kind: str
    target_id: str
    #: The full new state, not a difference; None for "none".
    value: Mapping[str, Any] | None
    actor: str
    request_id: str
    #: The newest record the caller has seen for the target; 0 for none.
    prior_seq: int = 0
    reason: str | None = None
    group_id: str | None = None


def _record(row: Any) -> ChangeRecord:
    recorded_at = row[1]
    if isinstance(recorded_at, str):
        recorded_at = datetime.fromisoformat(recorded_at)
    return ChangeRecord(
        seq=int(row[0]),
        recorded_at=recorded_at,
        actor=row[2],
        reason=row[3],
        request_id=row[4],
        group_id=row[5],
        target_kind=row[6],
        target_id=row[7],
        value=json.loads(row[8]),
        prior_seq=int(row[9]),
    )


def append_change(execute: Execute, mark: str, change: ChangeRequest) -> ChangeRecord:
    """Add one record. A repeated request returns the record it made before."""
    target = (change.target_kind, change.target_id)
    where = f"target_kind = {mark} AND target_id = {mark}"
    value = json.dumps(
        None if change.value is None else dict(change.value), sort_keys=True
    )
    repeated = execute(
        f"SELECT {_COLUMNS} FROM change_record WHERE {where} AND request_id = {mark}",
        (*target, change.request_id),
    ).fetchone()
    if repeated is not None:
        record = _record(repeated)
        if record.value != json.loads(value):
            raise ValueError("This request id was used for another change.")
        return record
    newest = execute(
        f"SELECT {_COLUMNS} FROM change_record WHERE {where} ORDER BY seq DESC LIMIT 1",
        target,
    ).fetchone()
    current = _record(newest) if newest is not None else None
    if (current.seq if current else 0) != change.prior_seq:
        raise ChangeConflict(current)
    execute(
        "INSERT INTO change_record (recorded_at, actor, reason, request_id, group_id, "
        "target_kind, target_id, value, prior_seq) "
        f"VALUES ({', '.join([mark] * 9)})",
        (
            datetime.now(UTC).isoformat(),
            change.actor,
            change.reason,
            change.request_id,
            change.group_id or change.request_id,
            *target,
            value,
            change.prior_seq,
        ),
    )
    return _record(
        execute(
            f"SELECT {_COLUMNS} FROM change_record WHERE {where} ORDER BY seq DESC LIMIT 1",
            target,
        ).fetchone()
    )


def read_changes(
    execute: Execute, mark: str, target_kind: str, target_id: str | None = None
) -> list[ChangeRecord]:
    """Oldest first."""
    clause, parameters = f"target_kind = {mark}", [target_kind]
    if target_id is not None:
        clause += f" AND target_id = {mark}"
        parameters.append(target_id)
    return [
        _record(row)
        for row in execute(
            f"SELECT {_COLUMNS} FROM change_record WHERE {clause} ORDER BY seq",
            tuple(parameters),
        ).fetchall()
    ]
