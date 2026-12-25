"""Loan, budget, subscription and price files, kept row by row per import.

The figures of these kinds are rebuilt from the imports in force: in landing
order, the file landed last decides a row they share. ``imported_file_run`` and
``imported_file_row`` are a copy of the kept files, only ever added to; both can
be emptied and are read again. ``imported_file_kept`` holds, unchanged, rows
that no readable import accounts for. They count as loaded first.
"""

from __future__ import annotations

import json
import logging
import uuid
from collections.abc import Callable, Iterable
from contextlib import suppress
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, TypeVar, cast

from packages.domains.finance.pipelines.budget_models import (
    DIM_BUDGET,
    FACT_BUDGET_TARGET_TABLE,
    extract_budgets,
)
from packages.domains.finance.pipelines.budgets import load_canonical_budgets_bytes
from packages.domains.finance.pipelines.contract_price_models import (
    FACT_CONTRACT_PRICE_TABLE,
    extract_contract_rows,
)
from packages.domains.finance.pipelines.contract_prices import (
    load_canonical_contract_prices_bytes,
)
from packages.domains.finance.pipelines.loan_models import (
    DIM_LOAN,
    FACT_LOAN_REPAYMENT_SET_ASIDE_TABLE,
    FACT_LOAN_REPAYMENT_TABLE,
    extract_loan_dimensions,
)
from packages.domains.finance.pipelines.subscription_models import (
    DIM_CONTRACT,
    FACT_SUBSCRIPTION_CHARGE_TABLE,
    extract_contracts,
)
from packages.domains.finance.pipelines.subscriptions import (
    load_canonical_subscriptions_bytes,
)
from packages.domains.finance.pipelines.transaction_models import (
    TRANSFORMATION_AUDIT_TABLE,
)
from packages.domains.finance.pipelines.transaction_recompute import read_taken_back
from packages.domains.finance.pipelines.transformation_budgets import budget_target_facts
from packages.domains.finance.pipelines.transformation_contract_prices import (
    contract_price_facts,
)
from packages.domains.finance.pipelines.transformation_loans import loan_repayment_facts
from packages.domains.finance.pipelines.transformation_subscriptions import (
    subscription_facts,
)
from packages.pipelines.runs_in_force import ImportTakenBack, taken_back_run_ids
from packages.pipelines.stored_files import read_whole_files
from packages.storage.duckdb_store import DimensionDefinition, DuckDBStore

T = TypeVar("T")
_logger = logging.getLogger("homelab_analytics.imported_files")

RUN_TABLE = "imported_file_run"
ROW_TABLE = "imported_file_row"
KEPT_TABLE = "imported_file_kept"
_TABLES = {
    RUN_TABLE: [
        ("run_id", "VARCHAR PRIMARY KEY"),
        ("kind", "VARCHAR NOT NULL"),
        # ISO time in UTC: sorts as text.
        ("landed_at", "VARCHAR NOT NULL"),
        ("source_system", "VARCHAR"),
    ],
    ROW_TABLE: [
        ("run_id", "VARCHAR NOT NULL"),
        ("row_number", "INTEGER NOT NULL"),
        ("row", "VARCHAR NOT NULL"),
        ("PRIMARY KEY", "(run_id, row_number)"),
    ],
    KEPT_TABLE: [
        ("relation", "VARCHAR NOT NULL"),
        ("key", "VARCHAR NOT NULL"),
        ("run_id", "VARCHAR"),
        ("row", "VARCHAR NOT NULL"),
        ("PRIMARY KEY", "(relation, key)"),
    ],
}
_FAR_FUTURE = "9999-12-31"
_AMOUNTS = frozenset(
    {
        "amount",
        "unit_price",
        "target_amount",
        "payment_amount",
        "principal_portion",
        "interest_portion",
        "extra_amount",
        "principal",
        "annual_rate",
    }
)
_LISTED = 3


def _text(value: Any) -> str | None:
    return None if value is None else str(value)


def _serialize_subscription(row: Any) -> dict[str, Any]:
    return {
        "contract_id": row.contract_id,
        "service_name": row.service_name,
        "provider": row.provider,
        "contract_type": "subscription",
        "billing_cycle": row.billing_cycle,
        "amount": str(row.amount),
        "currency": row.currency,
        "start_date": str(row.start_date),
        "end_date": _text(row.end_date),
    }


def _serialize_contract_price(row: Any) -> dict[str, Any]:
    return {
        "contract_id": row.contract_id,
        "contract_name": row.contract_name,
        "provider": row.provider,
        "contract_type": row.contract_type,
        "price_component": row.price_component,
        "billing_cycle": row.billing_cycle,
        "unit_price": str(row.unit_price),
        "currency": row.currency,
        "quantity_unit": row.quantity_unit,
        "valid_from": str(row.valid_from),
        "valid_to": _text(row.valid_to),
    }


def _serialize_budget(row: Any) -> dict[str, Any]:
    return {
        "budget_id": row.budget_id,
        "budget_name": row.budget_name,
        "category_id": row.category_id,
        "period_type": row.period_type,
        "target_amount": str(row.target_amount),
        "currency": row.currency,
        "period_label": row.effective_from,
    }


def _serialize_loan_repayment(row: Any) -> dict[str, Any]:
    return {
        "loan_id": row.loan_id,
        "repayment_date": str(row.repayment_date),
        "repayment_month": row.repayment_month,
        "payment_amount": str(row.payment_amount),
        "principal_portion": _text(row.principal_portion),
        "interest_portion": _text(row.interest_portion),
        "extra_amount": _text(row.extra_amount),
        "currency": row.currency,
        "loan_name": row.loan_name,
        "lender": row.lender,
        "loan_type": row.loan_type,
        "principal": _text(row.principal),
        "annual_rate": _text(row.annual_rate),
        "term_months": row.term_months,
        "start_date": _text(row.start_date),
        "payment_frequency": row.payment_frequency,
    }


def _read_loans(source: bytes) -> list[Any]:
    # Here, because the loan loader lives with the service that lands files.
    from packages.domains.finance.pipelines.loan_service import (
        load_canonical_loan_repayments_bytes,
    )

    return load_canonical_loan_repayments_bytes(source)


@dataclass(frozen=True)
class FileKind:
    name: str
    package_id: str
    #: A file with these columns is of this kind, whichever route it came by.
    columns: frozenset[str]
    read: Callable[[bytes], list[Any]]
    serialize: Callable[[Any], dict[str, Any]]
    fact_table: str
    fact_key: str
    facts: Callable[[list[dict[str, Any]], str | None], list[dict[str, Any]]]
    dimension: DimensionDefinition
    dimensions: Callable[[list[dict[str, Any]]], list[dict[str, Any]]]
    #: What a person calls one row.
    label: tuple[str, ...]
    amount: str


FILE_KINDS = {
    kind.name: kind
    for kind in (
        FileKind(
            "subscriptions",
            "builtin_subscriptions",
            frozenset(
                {"service_name", "provider", "billing_cycle", "amount", "currency", "start_date"}
            ),
            load_canonical_subscriptions_bytes,
            _serialize_subscription,
            FACT_SUBSCRIPTION_CHARGE_TABLE,
            "charge_id",
            subscription_facts,
            DIM_CONTRACT,
            extract_contracts,
            ("contract_name", "start_date"),
            "amount",
        ),
        FileKind(
            "contract_prices",
            "builtin_contract_prices",
            frozenset(
                {
                    "contract_name",
                    "provider",
                    "contract_type",
                    "price_component",
                    "billing_cycle",
                    "unit_price",
                    "currency",
                    "valid_from",
                }
            ),
            load_canonical_contract_prices_bytes,
            _serialize_contract_price,
            FACT_CONTRACT_PRICE_TABLE,
            "price_id",
            contract_price_facts,
            DIM_CONTRACT,
            extract_contract_rows,
            ("contract_name", "price_component", "valid_from"),
            "unit_price",
        ),
        FileKind(
            "budgets",
            "builtin_budgets",
            frozenset(
                {
                    "budget_name",
                    "category",
                    "period_type",
                    "target_amount",
                    "currency",
                    "effective_from",
                }
            ),
            load_canonical_budgets_bytes,
            _serialize_budget,
            FACT_BUDGET_TARGET_TABLE,
            "target_id",
            budget_target_facts,
            DIM_BUDGET,
            extract_budgets,
            ("budget_name", "category_id", "period_label"),
            "target_amount",
        ),
        FileKind(
            "loan_repayments",
            "builtin_loan_repayments",
            # Without the loan's details: earlier releases accepted such files.
            frozenset({"loan_id", "repayment_date", "payment_amount", "currency"}),
            _read_loans,
            _serialize_loan_repayment,
            FACT_LOAN_REPAYMENT_TABLE,
            "repayment_id",
            loan_repayment_facts,
            DIM_LOAN,
            extract_loan_dimensions,
            ("loan_id", "repayment_date"),
            "payment_amount",
        ),
    )
}


def file_kind(header: list[str] | tuple[str, ...]) -> FileKind | None:
    columns = set(header)
    return next((kind for kind in FILE_KINDS.values() if kind.columns <= columns), None)


def linked_kinds(names: Iterable[str]) -> list[FileKind]:
    """Kinds that write the same dimension are rebuilt together."""
    dimensions = {FILE_KINDS[name].dimension.table_name for name in names}
    return [kind for kind in FILE_KINDS.values() if kind.dimension.table_name in dimensions]


def label(kind: FileKind, fact: dict[str, Any]) -> str:
    parts = [str(fact[name]) for name in kind.label]
    # A budget is often named after its category.
    if kind.name == "budgets" and parts[0].casefold() == parts[1].casefold():
        del parts[1]
    return " ".join(parts)


def repeated_rows(kind: FileKind, source: bytes) -> tuple[list[str], int]:
    """(rows that disagree, rows that are only there twice) within one file."""
    rows = kind.read(source)
    seen: dict[str, tuple[int, Any]] = {}
    conflicts: list[str] = []
    repeats = 0
    for number, (row, fact) in enumerate(
        zip(rows, kind.facts([kind.serialize(row) for row in rows], None)), start=2
    ):
        first = seen.setdefault(str(fact[kind.fact_key]), (number, row))
        if first[0] == number:
            continue
        if first[1] == row:
            repeats += 1
        else:
            conflicts.append(f"{label(kind, fact)} (rows {first[0]} and {number})")
    return conflicts, repeats


def conflict_message(conflicts: list[str]) -> str:
    listed = "; ".join(conflicts[:_LISTED])
    if len(conflicts) > _LISTED:
        listed += f"; and {len(conflicts) - _LISTED} more"
    return (
        f"The file says two different things about the same row: {listed}. "
        "Keep one of them and upload the file again."
    )


_AMOUNT_LIMIT = Decimal(10) ** 12
#: Fields that are a fraction or a count, not money.
_LIMITS = {"annual_rate": Decimal(100), "term_months": Decimal(1201)}


def refusal(kind: FileKind, source: bytes) -> tuple[str, str] | None:
    """(code, what to tell) if no row of this file can count, else None."""
    try:
        rows = kind.read(source)
        bad = [
            str(number)
            for number, row in enumerate(rows, start=2)
            if any(
                value not in (None, "")
                and not (
                    (amount := Decimal(str(value))).is_finite()
                    and abs(amount) < _LIMITS.get(name, _AMOUNT_LIMIT)
                )
                for name, value in kind.serialize(row).items()
                if name in _AMOUNTS or name in _LIMITS
            )
        ]
        if bad:
            listed = ", ".join(bad[:_LISTED]) + (" and more" if len(bad) > _LISTED else "")
            return "unstorable_number", (
                f"The file has a number that cannot be stored, on row {listed}. "
                "Use ordinary numbers and upload the file again."
            )
        conflicts, _ = repeated_rows(kind, source)
    except (ArithmeticError, KeyError, TypeError, ValueError):
        return None  # Loading it says what is wrong.
    return ("conflicting_rows", conflict_message(conflicts)) if conflicts else None


def uncounted_reason(store: DuckDBStore, blob_store: Any, run: Any) -> str | None:
    """Why a saved file of one of these kinds never gets to count, if so."""
    kind = file_kind(run.header)
    if kind is None or not run.passed or is_loaded(store, run.run_id):
        return None
    try:
        source = kept_file_bytes(blob_store, run)
    except Exception:  # noqa: BLE001 - any storage backend
        return None
    found = refusal(kind, source)
    return found[1] if found else None


def uncounted_outcome(reason: str) -> dict[str, Any]:
    return {
        "new": 0,
        "same": 0,
        "changed": 0,
        "counts_nothing": True,
        "messages": [f"None of this file's rows count. {reason}"],
    }


# -- the tables --------------------------------------------------------------


def ensure_imported_file_storage(store: DuckDBStore) -> None:
    for table, columns in _TABLES.items():
        store.ensure_table(table, columns)


def is_imported(store: DuckDBStore, run_id: str) -> bool:
    return bool(store.fetchall(f"SELECT 1 FROM {RUN_TABLE} WHERE run_id = ?", [run_id]))


def is_loaded(store: DuckDBStore, run_id: str) -> bool:
    """Whether its rows are in the warehouse, so that its file is no longer needed."""
    return (
        is_imported(store, run_id)
        or run_id in _loaded_run_ids(store)
        # Set aside while it is taken back.
        or bool(store.fetchall(f"SELECT 1 FROM {KEPT_TABLE} WHERE run_id = ? LIMIT 1", [run_id]))
    )


def count_imported_files(store: DuckDBStore) -> int:
    return int(store.fetchall(f"SELECT count(*) FROM {RUN_TABLE}")[0][0])


def loaded_kinds(store: DuckDBStore) -> list[str]:
    return [
        str(kind)
        for (kind,) in store.fetchall(f"SELECT DISTINCT kind FROM {RUN_TABLE} ORDER BY kind")
    ]


def add_imported_file(
    store: DuckDBStore,
    kind: FileKind,
    rows: list[dict[str, Any]],
    *,
    run_id: str,
    landed_at: datetime,
    source_system: str | None,
) -> None:
    store.insert_rows_or_ignore(
        ROW_TABLE,
        [
            {"run_id": run_id, "row_number": number, "row": json.dumps(row)}
            for number, row in enumerate(rows)
        ],
    )
    store.insert_rows_or_ignore(
        RUN_TABLE,
        [
            {
                "run_id": run_id,
                "kind": kind.name,
                "landed_at": landed_at.astimezone(UTC).isoformat(),
                "source_system": source_system,
            }
        ],
    )
    now = datetime.now(UTC)
    # Stays when the two tables are emptied: it says that this run was loaded.
    store.insert_rows(
        TRANSFORMATION_AUDIT_TABLE,
        [
            {
                "audit_id": uuid.uuid4().hex[:16],
                "input_run_id": run_id,
                "started_at": now,
                "completed_at": now,
                "duration_ms": 0,
                "fact_rows": len(rows),
                "accounts_upserted": 0,
                "counterparties_upserted": 0,
            }
        ],
    )


@dataclass(frozen=True)
class _Ledger:
    run_id: str
    kind: str
    landed_at: str
    source_system: str | None


def _ledger(store: DuckDBStore) -> list[_Ledger]:
    return [
        _Ledger(*row)
        for row in store.fetchall(
            f"SELECT run_id, kind, landed_at, source_system FROM {RUN_TABLE} "
            "ORDER BY landed_at, run_id"
        )
    ]


def _rows_of(store: DuckDBStore, run_id: str) -> list[dict[str, Any]]:
    return [
        json.loads(row)
        for (row,) in store.fetchall(
            f"SELECT row FROM {ROW_TABLE} WHERE run_id = ? ORDER BY row_number", [run_id]
        )
    ]


def _kept(store: DuckDBStore, relation: str) -> list[tuple[str, str | None, dict[str, Any]]]:
    return [
        (key, run_id, json.loads(row))
        for key, run_id, row in store.fetchall(
            f"SELECT key, run_id, row FROM {KEPT_TABLE} WHERE relation = ? ORDER BY key",
            [relation],
        )
    ]


# -- rebuilding --------------------------------------------------------------


def _keep(store: DuckDBStore, relation: str, key: str, run_column: str, known: set[str]) -> None:
    """Set aside what no import in the tables accounts for, as it first was."""
    store.insert_rows_or_ignore(
        KEPT_TABLE,
        [
            {
                "relation": relation,
                "key": str(row[key]),
                "run_id": row[run_column],
                "row": json.dumps(row, default=str),
            }
            for row in store.fetchall_dicts(f"SELECT * FROM {relation}")
            if row[run_column] not in known
        ],
    )


def _restore_dimension(
    store: DuckDBStore, dimension: DimensionDefinition, excluded: set[str]
) -> None:
    newest: dict[tuple[str, ...], dict[str, Any]] = {}
    rows = [
        row for _, run_id, row in _kept(store, dimension.table_name) if run_id not in excluded
    ]
    for row in sorted(rows, key=lambda row: (row["valid_to"], row["valid_from"])):
        row["is_current"] = False
        newest[tuple(row[name] for name in dimension.natural_key_columns)] = row
    for row in newest.values():
        row.update(is_current=True, valid_to=_FAR_FUTURE)
    store.insert_rows(dimension.table_name, rows)


def rebuild_imported_files(
    store: DuckDBStore, names: Iterable[str], taken_back: frozenset[str]
) -> None:
    """Make facts and dimension versions of these kinds what the imports in force say."""
    kinds = linked_kinds(names)
    if not kinds:
        return
    dimensions = {kind.dimension.table_name: kind.dimension for kind in kinds}
    with store.atomic():
        ledger = _ledger(store)
        known = {entry.run_id for entry in ledger}
        for kind in kinds:
            _keep(store, kind.fact_table, kind.fact_key, "run_id", known)
        for dimension in dimensions.values():
            _keep(store, dimension.table_name, dimension.surrogate_key_column, "source_run_id", known)
        for table in [kind.fact_table for kind in kinds] + list(dimensions):
            store.execute(f"DELETE FROM {table}")

        excluded = known | taken_back
        for dimension in dimensions.values():
            _restore_dimension(store, dimension, excluded)
        facts = {
            kind.name: {
                key: row for key, run_id, row in _kept(store, kind.fact_table)
                if run_id not in excluded
            }
            for kind in kinds
        }
        for entry in ledger:
            if entry.run_id in taken_back or entry.kind not in facts:
                continue
            kind = FILE_KINDS[entry.kind]
            rows = _rows_of(store, entry.run_id)
            store.upsert_dimension_rows(
                kind.dimension,
                kind.dimensions(rows),
                effective_date=datetime.fromisoformat(entry.landed_at).date(),
                source_system=entry.source_system,
                source_run_id=entry.run_id,
            )
            for fact in kind.facts(rows, entry.run_id):
                facts[kind.name][fact[kind.fact_key]] = fact
        for kind in kinds:
            store.insert_rows(kind.fact_table, list(facts[kind.name].values()))


# -- reading kept files ------------------------------------------------------


def on_warehouse(
    transformation_service: Any, label: str, fn: Callable[[Any], T], *, write: bool
) -> T:
    """Run ``fn(service)`` on one warehouse handle that no other thread gets meanwhile."""
    sessions = getattr(transformation_service, "warehouse_sessions", None)
    if sessions is not None:
        return cast(T, sessions.call(label, fn, write=write))
    return fn(transformation_service)


def _loaded_run_ids(store: DuckDBStore) -> set[str]:
    """Runs whose rows reached the warehouse, by any release."""
    queries = [f"SELECT run_id FROM {kind.fact_table}" for kind in FILE_KINDS.values()]
    queries.append(f"SELECT run_id FROM {FACT_LOAN_REPAYMENT_SET_ASIDE_TABLE}")
    queries.append(f"SELECT input_run_id FROM {TRANSFORMATION_AUDIT_TABLE}")
    return {str(row[0]) for row in store.fetchall(" UNION ".join(queries)) if row[0]}


def unread_imported_files(store: DuckDBStore, runs: Iterable[Any]) -> list[Any]:
    read = {entry.run_id for entry in _ledger(store)}
    loaded = _loaded_run_ids(store) - read
    return [
        run for run in runs if run.passed and run.run_id in loaded and file_kind(run.header)
    ]


def kept_rows_of(blob_store: Any, run: Any) -> list[dict[str, Any]]:
    """What the kept file of a run says, ready to load."""
    kind = file_kind(run.header)
    assert kind is not None
    return [kind.serialize(row) for row in kind.read(kept_file_bytes(blob_store, run))]


def kept_file_bytes(blob_store: Any, run: Any) -> bytes:
    """What was booked; raises unless the stored files are whole."""
    return read_whole_files(run, blob_store).canonical


def keep_imported_file(
    transformation_service: Any,
    rows: list[dict[str, Any]],
    *,
    run: Any,
    kind: FileKind,
) -> None:
    """Keep the rows of a file that was loaded before they were kept."""

    def keep(service: Any) -> None:
        with service.store.atomic():
            _add_file_of(service.store, kind, rows, run)

    on_warehouse(transformation_service, "imported_files.keep", keep, write=True)


def _add_file_of(store: DuckDBStore, kind: FileKind, rows: list[dict[str, Any]], run: Any) -> None:
    add_imported_file(
        store,
        kind,
        rows,
        run_id=run.run_id,
        landed_at=run.created_at,
        source_system=run.source_name,
    )


def load_imported_file(
    transformation_service: Any,
    rows: list[dict[str, Any]],
    *,
    run: Any,
    kind: FileKind,
) -> int:
    """Keep the file's rows and rebuild its kind, as one transaction."""

    def load(service: Any) -> int:
        store = service.store
        with store.atomic():
            metadata = service._run_metadata_store
            taken_back = (
                read_taken_back(store) if metadata is None else taken_back_run_ids(metadata)
            )
            # Asked while holding the write lock: it may have been taken back since
            # it was uploaded.
            if run.run_id in taken_back:
                raise ImportTakenBack(run.run_id)
            _add_file_of(store, kind, rows, run)
            rebuild_imported_files(store, {kind.name}, taken_back)
        distinct = len({fact[kind.fact_key] for fact in kind.facts(rows, None)})
        service._record_lineage(
            run_id=run.run_id,
            source_system=run.source_name,
            records=[
                (kind.dimension.table_name, "dimension", len(kind.dimensions(rows))),
                (kind.fact_table, "fact", distinct),
            ],
        )
        return distinct

    return on_warehouse(transformation_service, "imported_files.load", load, write=True)


def read_imported_files(
    metadata_repository: Any, blob_store: Any, transformation_service: Any
) -> tuple[list[str], list[str]]:
    """Read every loaded run not read yet. Returns the run ids (read, unreadable).

    A file that cannot be read never fails an import: its rows stay as they are,
    and it is tried again next time.
    """
    read: list[str] = []
    unreadable: list[str] = []
    for run in unread_imported_files(
        transformation_service.store, metadata_repository.list_runs()
    ):
        kind = file_kind(run.header)
        assert kind is not None
        try:
            found = refusal(kind, kept_file_bytes(blob_store, run))
            if found is not None and found[0] == "unstorable_number":
                raise ValueError(found[1])
            rows = kept_rows_of(blob_store, run)
        except Exception:  # noqa: BLE001 - any storage backend; logged and retried
            _logger.warning(
                "kept file could not be read", extra={"run_id": run.run_id}, exc_info=True
            )
            unreadable.append(run.run_id)
            continue
        keep_imported_file(transformation_service, rows, run=run, kind=kind)
        read.append(run.run_id)
    return read, unreadable


# -- saying what a file did --------------------------------------------------


def _plain(name: str, value: Any) -> str | None:
    if value in (None, ""):
        return None
    if name in _AMOUNTS:
        number = Decimal(str(value))
        if number == number.quantize(Decimal("0.01")):
            return f"{number:.2f}"
        return f"{number.normalize():f}"
    return str(value)


def _differences(kind: FileKind, old: dict[str, Any], new: dict[str, Any]) -> list[str]:
    names = [
        name
        for name in new
        if name not in {"run_id", "source_run_id", kind.fact_key}
        and not name.endswith("_id")
        and name in old
        and _plain(name, old[name]) != _plain(name, new[name])
    ]
    if names == [kind.amount]:
        return [f"{_plain(kind.amount, old[kind.amount])} -> {_plain(kind.amount, new[kind.amount])}"]
    return [
        f"{name.replace('_', ' ')} {_plain(name, old[name]) or 'none'} -> "
        f"{_plain(name, new[name]) or 'none'}"
        for name in names
    ]


def keys_of(store: DuckDBStore, kind: FileKind, run_id: str) -> set[str]:
    """The rows a run's file has, whether or not it decides them."""
    keys = {fact[kind.fact_key] for fact in kind.facts(_rows_of(store, run_id), run_id)}
    if keys:
        return keys
    # Not read: what is known to be its own.
    kept = {key for key, owner, _ in _kept(store, kind.fact_table) if owner == run_id}
    return kept | {
        str(row[0])
        for row in store.fetchall(
            f"SELECT {kind.fact_key} FROM {kind.fact_table} WHERE run_id = ?", [run_id]
        )
    }


def facts_in_force(
    store: DuckDBStore,
    kind: FileKind,
    taken_back: frozenset[str],
    *,
    before: tuple[str, str] | None = None,
) -> dict[str, tuple[dict[str, Any], str | None]]:
    """Each row by key, with the run that decides it."""
    ledger = _ledger(store)
    known = {entry.run_id for entry in ledger}
    excluded = known | taken_back
    state: dict[str, tuple[dict[str, Any], str | None]] = {
        key: (row, run_id)
        for key, run_id, row in _kept(store, kind.fact_table)
        if run_id not in excluded
    }
    for row in store.fetchall_dicts(f"SELECT * FROM {kind.fact_table}"):
        if row["run_id"] not in excluded:
            state.setdefault(str(row[kind.fact_key]), (row, row["run_id"]))
    for entry in ledger:
        if entry.kind != kind.name or entry.run_id in taken_back:
            continue
        if before is not None and (entry.landed_at, entry.run_id) >= before:
            continue
        for fact in kind.facts(_rows_of(store, entry.run_id), entry.run_id):
            state[fact[kind.fact_key]] = (fact, entry.run_id)
    return state


def file_outcome(
    store: DuckDBStore,
    run_id: str,
    taken_back: frozenset[str],
    file_name: Callable[[str], str | None],
) -> dict[str, Any] | None:
    """How many rows of a loaded file are new, already here or replace a value."""
    ledger = _ledger(store)
    entry = next((entry for entry in ledger if entry.run_id == run_id), None)
    if entry is None or run_id in taken_back:
        return None
    kind = FILE_KINDS[entry.kind]
    rows = _rows_of(store, run_id)
    facts = {fact[kind.fact_key]: fact for fact in kind.facts(rows, run_id)}
    earlier = facts_in_force(store, kind, taken_back, before=(entry.landed_at, run_id))
    now = facts_in_force(store, kind, taken_back)
    new = same = superseded = 0
    changed: list[tuple[str, str | None]] = []
    for key, fact in facts.items():
        if key not in earlier:
            new += 1
        elif not _differences(kind, earlier[key][0], fact):
            same += 1
        else:
            old, source = earlier[key]
            changed.append(
                (f"{label(kind, fact)}, {', '.join(_differences(kind, old, fact))}", source)
            )
        if key in now and now[key][1] != run_id and _differences(kind, fact, now[key][0]):
            superseded += 1

    counted = [
        f"{_rows(count)} {one if count == 1 else many}"
        for count, one, many in (
            (new, "is new", "are new"),
            (same, "was already here", "were already here"),
            (len(changed), "changes a value", "change a value"),
        )
        if count
    ]
    messages = [", ".join(counted) + "."] if counted else []
    if changed:
        names = list(
            dict.fromkeys(
                _name_of(source, file_name)
                for _, source in changed
            )
        )
        messages.append(
            f"{_rows(len(changed))} {'replaces' if len(changed) == 1 else 'replace'} values "
            f"from {' and '.join(names[:_LISTED])}: {_listed([text for text, _ in changed])}."
        )
    definitions = _definition_changes(store, kind, ledger, entry, rows, taken_back)
    if definitions:
        messages.append(f"It also changes the loan's details: {_listed(definitions)}.")
    if superseded:
        messages.append(
            f"{_rows(superseded)} {'has' if superseded == 1 else 'have'} another value in a file "
            "loaded later, which still counts."
        )
    repeats = len(rows) - len(facts)
    if repeats:
        messages.append(
            f"{_rows(repeats)} {'is' if repeats == 1 else 'are'} in the file twice "
            "and counted once."
        )
    return {"new": new, "same": same, "changed": len(changed), "messages": messages}


def _name_of(run_id: str | None, file_name: Callable[[str], str | None]) -> str:
    name = None
    if run_id:
        with suppress(KeyError):  # An earlier release's row without a run record.
            name = file_name(run_id)
    return name or "an earlier import"


def _definition_changes(
    store: DuckDBStore,
    kind: FileKind,
    ledger: list[_Ledger],
    entry: _Ledger,
    rows: list[dict[str, Any]],
    taken_back: frozenset[str],
) -> list[str]:
    """A loan's details are not part of a repayment row, so say when they change."""
    if kind.dimension != DIM_LOAN:
        return []
    known = {
        row["loan_id"]: row
        for _, run_id, row in _kept(store, DIM_LOAN.table_name)
        if run_id not in taken_back
    }
    for other in ledger:
        if other.kind != kind.name or other.run_id in taken_back:
            continue
        if (other.landed_at, other.run_id) >= (entry.landed_at, entry.run_id):
            continue
        known.update(
            {row["loan_id"]: row for row in kind.dimensions(_rows_of(store, other.run_id))}
        )
    return [
        f"{row['loan_name']}, {', '.join(_differences(kind, known[row['loan_id']], row))}"
        for row in kind.dimensions(rows)
        if row["loan_id"] in known and _differences(kind, known[row["loan_id"]], row)
    ]


def _rows(count: int) -> str:
    return "1 row" if count == 1 else f"{count} rows"


def _listed(entries: list[str]) -> str:
    shown = "; ".join(entries[:_LISTED])
    if len(entries) > _LISTED:
        shown += f"; and {len(entries) - _LISTED} more"
    return shown
