"""The one stored answer about a recipient's number: "this is my own account".

The number lives in the kept files and in the answer's change record, nowhere
else: the warehouse gets row and answer ids, people see its last four digits,
and a question is addressed by the run and row of its first payment.

An answer is a ``change_record`` of kind ``own_account``; its value is
``{"number", "account_id", "own"}``, or none once it is taken back.
"""

from __future__ import annotations

import logging
from collections import defaultdict
from collections.abc import Mapping
from contextlib import suppress
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from packages.domains.finance.pipelines.account_transaction_service import (
    AccountTransactionService,
)
from packages.domains.finance.pipelines.bank_references import read_bank_references
from packages.domains.finance.pipelines.op_account_export import (
    is_op_export,
    recipient_numbers,
)
from packages.domains.finance.pipelines.own_number_links import (
    NUMBER_ACCOUNT_TABLE,
    NUMBER_PAYMENT_TABLE,
    TRANSFER_LINK_VIEW,
    Movement,
    account_identity,
    answered_payments,
    pair_by_date,
)
from packages.domains.finance.pipelines.same_bookings import read_pair_answers, write_answers
from packages.domains.finance.pipelines.transaction_models import (
    BANK_TRANSACTION_IDENTITY_STRATEGY,
    FACT_TRANSACTION_CURRENT_TABLE,
    MART_MONTHLY_CASHFLOW_TABLE,
)
from packages.domains.finance.pipelines.transaction_recompute import (
    read_import_mark,
    read_taken_back,
    recompute_transactions,
    write_import_mark,
)
from packages.pipelines.account_overlap import books_accounts, read_stored_files
from packages.pipelines.identity_strategy import resolve_entity_key
from packages.pipelines.imported_files import on_warehouse
from packages.pipelines.runs_in_force import (
    ANSWERS,
    OWN_ACCOUNT,
    SAME_BOOKING,
    ChangeReader,
    taken_back_run_ids,
)
from packages.storage.change_record import ChangeRecord
from packages.storage.duckdb_store import DuckDBStore
from packages.storage.run_metadata import IngestionRunRecord

_logger = logging.getLogger("homelab_analytics.own_numbers")

#: The mark that says up to which answer the warehouse rows are written.
_MARK = "own_accounts"
_PAIR_MARK = "same_bookings"
#: ``change_record.reason`` of an answer that was brought back, not given again.
BROUGHT_BACK = "brought_back"


@dataclass(frozen=True)
class RecipientPayment:
    run_id: str
    row_number: int
    entity_key: str
    payee: str
    number: str


@dataclass(frozen=True)
class Answer:
    target_id: str
    number: str
    #: The newest state; None once it was taken back.
    value: dict[str, Any] | None
    #: The last thing that was answered, taken back or not.
    said: dict[str, Any]
    records: list[ChangeRecord]


def normalise_number(number: str) -> str:
    return "".join(number.split()).upper()


def ends(number: str) -> str:
    return number[-4:]


def read_answers(metadata_repository: ChangeReader) -> list[Answer]:
    """Every number that was ever answered, oldest first."""
    records: dict[str, list[ChangeRecord]] = defaultdict(list)
    for record in metadata_repository.list_changes(OWN_ACCOUNT):
        records[record.target_id].append(record)
    answers = []
    for target_id, history in records.items():
        said = [record.value for record in history if record.value]
        if said:
            answers.append(
                Answer(
                    target_id,
                    str(said[-1]["number"]),
                    history[-1].value,
                    said[-1],
                    history,
                )
            )
    return answers


# Kept files never change, so each is read once per process.
_read: dict[str, list[RecipientPayment]] = {}


def recipient_payments(
    service: AccountTransactionService, run: IngestionRunRecord
) -> list[RecipientPayment]:
    """The money out of this file that names the recipient's account number.

    Raises unless the upload is there, whole.
    """
    if run.run_id in _read:
        return _read[run.run_id]
    stored = read_stored_files(run, service.blob_store)
    if stored.source is None:
        raise FileNotFoundError(run.run_id)
    found = []
    numbers = recipient_numbers(stored.source) if is_op_export(stored.source) else []
    # A column mapping may have booked other rows than the file has: then
    # which row went where is not known.
    if len(numbers) == len(stored.rows):
        for index, (row, recipient) in enumerate(zip(stored.rows, numbers, strict=True)):
            recipient = normalise_number(recipient)
            if not (recipient and row.amount < 0 and row.account_id):
                continue
            key = resolve_entity_key(
                {
                    "account_id": row.account_id,
                    "provider_transaction_ref": row.provider_transaction_ref,
                },
                BANK_TRANSACTION_IDENTITY_STRATEGY,
            ).entity_key
            found.append(
                RecipientPayment(run.run_id, index, key, row.counterparty_name, recipient)
            )
    _read[run.run_id] = found
    return found


def _all_payments(
    service: AccountTransactionService,
) -> tuple[list[RecipientPayment], set[str]]:
    """Of every passed run, taken back or not; and the runs that can't be read."""
    payments: list[RecipientPayment] = []
    unreadable = set()
    for run in service.metadata_repository.list_runs():
        if not (run.passed and books_accounts(run.header)):
            continue
        try:
            payments += recipient_payments(service, run)
        except Exception as exc:  # noqa: BLE001 - any storage backend; tried again
            # No traceback: an error about a row could quote its number.
            _logger.warning(
                "kept file could not be read for recipients",
                extra={"run_id": run.run_id, "error": type(exc).__name__},
            )
            unreadable.add(run.run_id)
    return payments, unreadable


def _write_payments(
    store: DuckDBStore,
    service: AccountTransactionService,
    assume: Mapping[str, str] | None = None,
) -> None:
    """Write which rows went to an own account. Call inside a transaction."""
    # Read inside the lock: an older answer must not win.
    answers = read_answers(service.metadata_repository)
    answered = {
        answer.number: (answer.target_id, str(answer.value["account_id"]))
        for answer in answers
        if answer.value and answer.value.get("own")
    }
    for number, account_id in (assume or {}).items():
        answered[number] = ("preview", account_id)
    stored = {
        (str(run_id), int(row)): (str(key), str(target))
        for run_id, row, key, target in store.fetchall(
            f"SELECT run_id, row_number, entity_key, target_id FROM {NUMBER_PAYMENT_TABLE}"
        )
    }
    stored_accounts = dict(
        store.fetchall(f"SELECT target_id, account_id FROM {NUMBER_ACCOUNT_TABLE}")
    )
    accounts = {target: account for target, account in answered.values()}
    wanted: dict[tuple[str, int], tuple[str, str]] = {}
    if answered:
        payments, unreadable = _all_payments(service)
        # A file that can't be read now keeps what was read from it before.
        wanted = {
            key: row
            for key, row in stored.items()
            if key[0] in unreadable and row[1] in accounts
        }
        wanted |= {
            (p.run_id, p.row_number): (p.entity_key, answered[p.number][0])
            for p in payments
            if p.number in answered
        }
    if wanted != stored or accounts != stored_accounts:
        store.execute(f"DELETE FROM {NUMBER_PAYMENT_TABLE}")
        store.execute(f"DELETE FROM {NUMBER_ACCOUNT_TABLE}")
        store.insert_rows(
            NUMBER_PAYMENT_TABLE,
            [
                {"run_id": run_id, "row_number": row, "entity_key": key, "target_id": target}
                for (run_id, row), (key, target) in sorted(wanted.items())
            ],
        )
        store.insert_rows(
            NUMBER_ACCOUNT_TABLE,
            [{"target_id": t, "account_id": a} for t, a in sorted(accounts.items())],
        )
    newest = max((a.records[-1].seq for a in answers), default=0)
    if not assume and read_import_mark(store, _MARK) != newest:
        write_import_mark(store, _MARK, newest)


def read_own_number_payments(
    service: AccountTransactionService, transformation_service: Any
) -> None:
    """Bring the warehouse's rows up to the answers and the kept files."""
    if read_answers(service.metadata_repository):
        # Read the files before the warehouse is held.
        _all_payments(service)

    def write(owner: Any) -> None:
        with owner.store.atomic():
            _write_payments(owner.store, service)

    on_warehouse(transformation_service, "own_accounts.payments", write, write=True)


def figures_seq(store: DuckDBStore, metadata_repository: ChangeReader, seq: int) -> int:
    """How far figures computed now can claim to be, of ``seq``.

    Not past an answer whose rows are not written yet.
    """
    waiting = [
        record.seq
        for kind, mark in ((OWN_ACCOUNT, _MARK), (SAME_BOOKING, _PAIR_MARK))
        for record in metadata_repository.list_changes(kind)
        if record.seq > read_import_mark(store, mark)
    ]
    return min(min(waiting, default=seq + 1) - 1, seq)


def answered_since(metadata_repository: ChangeReader, seq: int) -> bool:
    return any(r.seq > seq for kind in ANSWERS for r in metadata_repository.list_changes(kind))


def read_same_booking_answers(metadata_repository: ChangeReader, transformation: Any) -> None:
    """Bring the warehouse up to the answers about same bookings."""

    def write(owner: Any) -> None:
        with owner.store.atomic():
            # Read inside the lock: an older answer must not win.
            answers, newest = read_pair_answers(metadata_repository)
            write_answers(owner.store, answers)
            if read_import_mark(owner.store, _PAIR_MARK) != newest:
                write_import_mark(owner.store, _PAIR_MARK, newest)

    if read_pair_answers(metadata_repository)[1]:
        on_warehouse(transformation, "same_bookings.answers", write, write=True)


def read_account_files(
    service: AccountTransactionService, transformation_service: Any
) -> None:
    """What an import's kept file says beyond its transactions."""
    read_bank_references(service, transformation_service)
    read_own_number_payments(service, transformation_service)
    read_same_booking_answers(service.metadata_repository, transformation_service)

    def pair(owner: Any) -> None:
        # Here, because it reads the transfers, which read this module.
        from packages.domains.finance.pipelines.recount import recount_once

        recount_once(owner.store)
        # The references read just now say which files are bank exports.
        recompute_transactions(owner.store, (), read_taken_back(owner.store))

    on_warehouse(transformation_service, "same_bookings.pair", pair, write=True)


def number_at(service: AccountTransactionService, run_id: str, row_number: int) -> str | None:
    """The recipient number of one payment, as a question's address names it."""
    try:
        run = service.get_run(run_id)
    except KeyError:
        return None
    if not (run.passed and books_accounts(run.header)):
        return None
    try:
        found = recipient_payments(service, run)
    except Exception:  # noqa: BLE001 - a lost file asks no question
        return None
    return next((p.number for p in found if p.row_number == row_number), None)


def _totals(amounts: list[tuple[str, Decimal]]) -> list[dict[str, str]]:
    by_currency: dict[str, Decimal] = defaultdict(Decimal)
    for currency, amount in amounts:
        by_currency[currency] += amount
    return [
        {"currency": currency, "amount": f"{amount:.2f}"}
        for currency, amount in sorted(by_currency.items())
    ]


def open_questions(
    service: AccountTransactionService, warehouse: Any
) -> list[dict[str, Any]]:
    """Numbers without an answer whose payments match money in on another account.

    ``number`` is for the caller's own use and must not be shown.
    """
    store = warehouse.store
    answered = {a.number for a in read_answers(service.metadata_repository) if a.value}
    taken_back = taken_back_run_ids(service.metadata_repository)
    payments, _ = _all_payments(service)
    by_number: dict[str, list[RecipientPayment]] = defaultdict(list)
    for payment in payments:
        if payment.number not in answered and payment.run_id not in taken_back:
            by_number[payment.number].append(payment)
    if not by_number:
        return []
    facts = {
        str(row["entity_key"]): row
        for row in store.fetchall_dicts(
            f"""
            SELECT entity_key, booked_at, account_id, counterparty_name, amount,
                   normalized_currency AS currency,
                   {account_identity('account_id')} AS account
            FROM {FACT_TRANSACTION_CURRENT_TABLE}
            """
        )
    }
    linked = {
        str(key)
        for row in store.fetchall(
            f"SELECT income_entity_key, expense_entity_key FROM {TRANSFER_LINK_VIEW}"
        )
        for key in row
    }
    receipts: dict[str, dict[tuple[str, Decimal], list[Movement]]] = defaultdict(
        lambda: defaultdict(list)
    )
    names: dict[str, str] = {}
    for key, fact in sorted(facts.items()):
        if fact["amount"] > 0 and key not in linked:
            names.setdefault(fact["account"], fact["account_id"])
            receipts[fact["account"]][(fact["currency"], fact["amount"])].append(
                Movement(fact["booked_at"], key)
            )

    questions = []
    for number, found in sorted(by_number.items()):
        open_ = sorted(
            {
                p.entity_key: p
                for p in sorted(found, key=lambda p: p.run_id, reverse=True)
                if p.entity_key in facts
                and p.entity_key not in linked
                and facts[p.entity_key]["amount"] < 0
            }.values(),
            key=lambda p: (facts[p.entity_key]["booked_at"], p.entity_key),
        )
        accounts = []
        for account, by_amount in sorted(receipts.items()):
            wanted: dict[tuple[str, Decimal], list[Movement]] = defaultdict(list)
            for payment in open_:
                fact = facts[payment.entity_key]
                if fact["account"] != account:
                    wanted[(fact["currency"], -fact["amount"])].append(
                        Movement(fact["booked_at"], payment.entity_key)
                    )
            matched = [
                key
                for key, group in wanted.items()
                for _ in pair_by_date(group, by_amount.get(key, []))
            ]
            if matched:
                accounts.append(
                    {
                        "account_id": names[account],
                        "count": len(matched),
                        "totals": _totals(matched),
                    }
                )
        if accounts:
            first = open_[0]
            questions.append(
                {
                    "number": number,
                    "run_id": first.run_id,
                    "row_number": first.row_number,
                    "ends": ends(number),
                    "payee": facts[first.entity_key]["counterparty_name"],
                    "first": facts[first.entity_key]["booked_at"],
                    "accounts": accounts,
                }
            )
    return sorted(questions, key=lambda q: (q["first"], q["ends"], q["run_id"], q["row_number"]))


def describe_answers(
    service: AccountTransactionService, warehouse: Any
) -> list[dict[str, Any]]:
    """Every answer, newest first, and what it does to the figures now."""
    answers = read_answers(service.metadata_repository)
    if not answers:
        return []
    payees: dict[str, str] = {}
    for payment in _all_payments(service)[0]:
        payees.setdefault(payment.number, payment.payee)
    moved: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in answered_payments(warehouse.store):
        moved[str(row["target_id"])].append(row)
    described = []
    for answer in sorted(answers, key=lambda a: a.records[-1].seq, reverse=True):
        account_id = answer.said.get("account_id")
        no_file = bool(
            answer.value
            and answer.value.get("own")
            and not warehouse.store.fetchall(
                f"SELECT 1 FROM {FACT_TRANSACTION_CURRENT_TABLE} WHERE "
                f"{account_identity('account_id')} = {account_identity('?')} LIMIT 1",
                [account_id],
            )
        )
        rows = moved.get(answer.target_id, [])
        left_out = [(r["currency"], -r["amount"]) for r in rows if r["found"]]
        described.append(
            {
                "answer_id": answer.target_id,
                "ends": ends(answer.number),
                "payee": payees.get(answer.number, ""),
                "own": bool(answer.said.get("own")),
                "account_id": account_id,
                "no_file": no_file,
                "taken_back": answer.value is None,
                "changes": _history(answer.records),
                "left_out_count": len(left_out),
                "left_out_totals": _totals(left_out),
                "not_found": [
                    {
                        "booked_at": r["booked_at"].isoformat(),
                        "amount": f"{-r['amount']:.2f}",
                        "currency": r["currency"],
                        "payee": r["counterparty_name"],
                    }
                    for r in rows
                    if not r["found"]
                ],
            }
        )
    return described


def _history(records: list[ChangeRecord]) -> list[dict[str, Any]]:
    return [
        {
            "seq": record.seq,
            "action": "taken_back"
            if record.value is None
            else "brought_back"
            if record.reason == BROUGHT_BACK
            else "answered",
            "actor": record.actor,
            "at": record.recorded_at.isoformat(),
            "own": record.value.get("own") if record.value else None,
            "account_id": record.value.get("account_id") if record.value else None,
        }
        for record in records
    ]


class _Undo(Exception):
    pass


def preview_own_account(
    service: AccountTransactionService,
    warehouse: Any,
    number: str,
    account_id: str,
) -> list[dict[str, str]]:
    """The months that "yes" would change: do it, read, and roll it back.

    ``warehouse`` must be a real service held for the whole call.
    """
    store = warehouse.store

    def months() -> dict[tuple[str, str], tuple[Any, Any]]:
        return {
            (row["booking_month"], row["currency"]): (row["income"], row["expense"])
            for row in store.fetchall_dicts(f"SELECT * FROM {MART_MONTHLY_CASHFLOW_TABLE}")
        }

    changed: list[dict[str, str]] = []
    with suppress(_Undo), store.atomic():
        before = months()
        _write_payments(store, service, assume={number: account_id})
        # Not through the service: that would record confidence as well.
        warehouse.publication_refresh_registry.refresh(warehouse, (MART_MONTHLY_CASHFLOW_TABLE,))
        after = months()
        nothing = (0, 0)
        changed = [
            {
                "month": key[0],
                "currency": key[1],
                "income_before": str(before.get(key, nothing)[0]),
                "income_after": str(after.get(key, nothing)[0]),
                "expense_before": str(before.get(key, nothing)[1]),
                "expense_after": str(after.get(key, nothing)[1]),
            }
            for key in sorted(before.keys() | after.keys())
            if before.get(key) != after.get(key)
        ]
        raise _Undo
    return changed
