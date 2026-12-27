"""One booking that two files hold counts once: the warehouse side of it.

A plain file's row that is the same booking as a bank export's row gets that
row's key, and the nth equal row of one file a key of its own; how a plain file
writes an amount (-10 or -10.00) makes no difference. Everything that
is computed from the observations then follows by itself, and taking back either
file leaves the other one's rows. ``transaction_rekeyed`` keeps the key a row was
loaded with, so it is worked out again from the start each time.

An answer is a ``change_record`` of kind ``same_booking`` about one possible pair;
its value is ``{"same": bool}``, or none once it is taken back.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from functools import lru_cache

from packages.domains.finance.pipelines.bank_references import BANK_REFERENCE_RUN_TABLE
from packages.domains.finance.pipelines.booking_pairs import (
    SAME_REFERENCE,
    Booking,
    amount_text,
    pair_bookings,
    plain_text,
    repeated_key,
    side_of,
    stored_amount,
)
from packages.domains.finance.pipelines.transaction_models import (
    BANK_TRANSACTION_IDENTITY_STRATEGY,
    IMPORT_TAKEN_BACK_TABLE,
    INGEST_BATCH_TABLE,
    TRANSACTION_OBSERVATION_TABLE,
)
from packages.pipelines.identity_strategy import resolve_entity_key
from packages.pipelines.runs_in_force import SAME_BOOKING, ChangeReader
from packages.storage.duckdb_store import DuckDBStore

REKEYED_TABLE = "transaction_rekeyed"
REKEYED_COLUMNS: list[tuple[str, str]] = [
    ("observation_id", "VARCHAR NOT NULL"),
    # The key the row was loaded with.
    ("loaded_key", "VARCHAR NOT NULL"),
    # Whether it now has the key of a bank export's row.
    ("paired", "BOOLEAN NOT NULL"),
]
ANSWER_TABLE = "same_booking_answer"
ANSWER_COLUMNS: list[tuple[str, str]] = [
    ("plain_key", "VARCHAR NOT NULL"),
    ("export_key", "VARCHAR NOT NULL"),
    ("same", "BOOLEAN NOT NULL"),
]

Answers = dict[tuple[str, str], bool]
_text = lru_cache(maxsize=50_000)(plain_text)


@dataclass(frozen=True)
class FileRow:
    """One row of an account file, from the file itself or from the warehouse."""

    booked_at: date
    account: str
    payee: str
    amount: Decimal
    currency: str
    #: The key that a reference of the row's own gives it.
    reference_key: str | None


def bookings_of_file(rows: Iterable[FileRow], *, is_export: bool) -> list[Booking]:
    """The rows of one file, in its order, as they are compared and counted.

    The figures and the page that shows what two files share both use this.
    """
    seen: dict[str, int] = defaultdict(int)
    bookings = []
    for row in rows:
        key = row.reference_key
        if key is None:
            key = resolve_entity_key(
                {
                    "booked_at": row.booked_at.isoformat(),
                    "account_id": row.account,
                    "amount": amount_text(row.amount),
                    "currency": row.currency,
                    "counterparty_name": row.payee,
                },
                BANK_TRANSACTION_IDENTITY_STRATEGY,
            ).entity_key
            seen[key] += 1
            key = repeated_key(key, seen[key])
        bookings.append(
            Booking(
                booked_at=row.booked_at,
                key=key,
                account=_text(row.account),
                currency=row.currency.strip().upper(),
                amount=stored_amount(row.amount),
                payee=_text(row.payee),
                own_reference=row.reference_key is not None and not is_export,
            )
        )
    return bookings


#: The key that ``bookings_of_file`` gives the first such row, in SQL. Only used to
#: find the rows to look at, so a row it gets wrong is just looked at too.
_FIRST_KEY = """
    left(sha256('booked_at:' || ob.booked_at || '|account_id:' || trim(ob.account_id)
        || '|amount:' || regexp_replace(ob.amount::VARCHAR, '0{1,2}$', '')
        || '|currency:' || trim(ob.currency)
        || '|counterparty_name:' || trim(ob.counterparty_name)), 16)
"""


def ensure_same_booking_storage(store: DuckDBStore) -> None:
    store.ensure_table(REKEYED_TABLE, REKEYED_COLUMNS)
    store.ensure_table(ANSWER_TABLE, ANSWER_COLUMNS)


def answer_target(plain_key: str, export_key: str) -> str:
    return f"{plain_key}:{export_key}"


def read_pair_answers(metadata_repository: ChangeReader) -> tuple[Answers, int]:
    """What was answered and not taken back, and the newest change to any answer."""
    newest: dict[str, bool | None] = {}
    seq = 0
    for record in metadata_repository.list_changes(SAME_BOOKING):
        newest[record.target_id] = None if record.value is None else bool(record.value["same"])
        seq = record.seq
    answers: Answers = {}
    for target, same in newest.items():
        if same is not None:
            plain_key, export_key = target.split(":")
            answers[plain_key, export_key] = same
    return answers, seq


def write_answers(store: DuckDBStore, answers: Mapping[tuple[str, str], bool]) -> None:
    if _stored_answers(store) == answers:
        return
    store.execute(f"DELETE FROM {ANSWER_TABLE}")
    store.insert_rows(
        ANSWER_TABLE,
        [
            {"plain_key": plain, "export_key": export, "same": same}
            for (plain, export), same in sorted(answers.items())
        ],
    )


def _stored_answers(store: DuckDBStore) -> Answers:
    return {
        (str(plain), str(export)): bool(same)
        for plain, export, same in store.fetchall(
            f"SELECT plain_key, export_key, same FROM {ANSWER_TABLE}"
        )
    }


@dataclass(frozen=True)
class Rekeying:
    #: What ``transaction_rekeyed`` should hold: observation -> (loaded key, paired).
    rekeyed: dict[str, tuple[str, bool]]
    #: The rows whose key has to change: observation -> (key now, wanted key).
    changed: dict[str, tuple[str, str]]


def plan_rekeying(store: DuckDBStore) -> Rekeying:
    """Compare the keys of the rows with what the files in force and answers give."""
    rows = store.fetchall(
        f"""
        WITH loaded AS (
            SELECT ob.*, b.run_id, {_FIRST_KEY} AS first_key, coalesce(r.loaded_key, ob.entity_key) AS loaded_key,
                   coalesce(r.paired, FALSE) AS paired,
                   NOT coalesce(b.run_id IN (SELECT run_id FROM {IMPORT_TAKEN_BACK_TABLE}), FALSE)
                       AS in_force,
                   coalesce(b.run_id IN (SELECT run_id FROM {BANK_REFERENCE_RUN_TABLE}
                                         WHERE reference_count > 0), FALSE) AS is_export
            FROM {TRANSACTION_OBSERVATION_TABLE} ob
            JOIN {INGEST_BATCH_TABLE} b USING (batch_id)
            LEFT JOIN {REKEYED_TABLE} r USING (observation_id)
            WHERE ob.entity_key IS NOT NULL
        ), counted AS (
            SELECT *,
                   match_tier <> 1 AND (
                       first_key <> loaded_key
                       OR count(*) OVER (PARTITION BY batch_id, loaded_key) > 1
                       OR count(*) OVER (PARTITION BY batch_id, first_key) > 1
                   ) AS is_special,
                   -- Where only one kind of file counts there is nothing to pair.
                   bool_or(in_force AND is_export) OVER ()
                       AND bool_or(in_force AND NOT is_export) OVER () AS both_kinds
            FROM loaded
        )
        SELECT observation_id, batch_id, loaded_key, entity_key, paired, in_force,
               is_export, both_kinds, match_tier, booked_at, account_id, currency,
               amount, counterparty_name
        FROM counted
        WHERE both_kinds OR is_special OR loaded_key <> entity_key OR paired
        ORDER BY batch_id, row_ordinal
        """
    )
    of_batch: dict[str, list[tuple]] = defaultdict(list)
    for row in rows:
        of_batch[row[1]].append(row)
    files: dict[bool, list[list[Booking]]] = {True: [], False: []}
    wanted: dict[str, tuple[str, str]] = {}
    current: dict[str, str] = {}
    plain_rows: dict[str, list[str]] = defaultdict(list)
    for batch_rows in of_batch.values():
        in_force, is_export, both_kinds = batch_rows[0][5:8]
        bookings = bookings_of_file(
            (
                FileRow(day, account, payee, amount, currency, row[2] if tier == 1 else None)
                for row in batch_rows
                for tier, day, account, currency, amount, payee in [row[8:]]
            ),
            is_export=is_export,
        )
        for row, booking in zip(batch_rows, bookings, strict=True):
            current[row[0]] = row[3]
            wanted[row[0]] = (row[2], booking.key)
            if in_force and both_kinds and not is_export:
                plain_rows[booking.key].append(row[0])
        if in_force and both_kinds:
            files[is_export].append(bookings)
    partner = {
        pair.plain: pair.export
        for pair in pair_bookings(
            side_of(files[False]), side_of(files[True]), _stored_answers(store)
        ).pairs
        if pair.why != SAME_REFERENCE
    }
    rekeyed: dict[str, tuple[str, bool]] = {}
    changed: dict[str, tuple[str, str]] = {}
    of_partner = {
        observation: export for own, export in partner.items() for observation in plain_rows[own]
    }
    for observation, (loaded, own) in wanted.items():
        key = of_partner.get(observation, own)
        if key != loaded:
            rekeyed[observation] = (loaded, observation in of_partner)
        if key != current[observation]:
            changed[observation] = (current[observation], key)
    return Rekeying(rekeyed, changed)


def rekey_observations(store: DuckDBStore) -> set[str]:
    """Give the rows the keys they should have; returns every key this touched."""
    plan = plan_rekeying(store)
    if not plan.changed:
        return set()
    store.execute(f"DELETE FROM {REKEYED_TABLE}")
    store.insert_rows(
        REKEYED_TABLE,
        [
            {"observation_id": observation, "loaded_key": loaded, "paired": paired}
            for observation, (loaded, paired) in sorted(plan.rekeyed.items())
        ],
    )
    observations = sorted(plan.changed)
    store.execute(
        f"""
        UPDATE {TRANSACTION_OBSERVATION_TABLE} AS ob SET entity_key = n.entity_key
        FROM (SELECT unnest(?::VARCHAR[]) AS observation_id,
                     unnest(?::VARCHAR[]) AS entity_key) n
        WHERE ob.observation_id = n.observation_id
        """,
        [observations, [plan.changed[observation][1] for observation in observations]],
    )
    return {key for keys in plan.changed.values() for key in keys}
