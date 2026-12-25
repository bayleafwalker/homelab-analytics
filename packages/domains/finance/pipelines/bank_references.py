"""The bank's own booking references, read back from the kept files.

``fact_transaction`` holds no reference (its key is a hash that includes it), so
every import is read the same way here, whichever release loaded it: from the
file kept at landing. Nothing is decided in this module. The two tables are a
copy of what the files say:

- ``transaction_bank_reference``: one row per file row, keyed by run and row number;
- ``transaction_bank_reference_run``: which runs have been read.

Rows are only ever added. Both tables can be emptied at any time; the next
import or start reads the files again.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from packages.domains.finance.pipelines.account_transaction_service import (
    ACCOUNT_TRANSACTION_CONTRACT,
    AccountTransactionService,
)
from packages.domains.finance.pipelines.account_transactions import (
    load_canonical_transactions_bytes,
)
from packages.domains.finance.pipelines.op_account_export import is_op_export
from packages.domains.finance.pipelines.transaction_models import (
    BANK_TRANSACTION_IDENTITY_STRATEGY,
)
from packages.pipelines.account_overlap import read_stored_files
from packages.pipelines.identity_strategy import resolve_entity_key
from packages.pipelines.run_context import read_run_manifest
from packages.pipelines.runs_in_force import runs_in_force
from packages.pipelines.stored_files import read_whole_copy
from packages.storage.duckdb_store import DuckDBStore
from packages.storage.run_metadata import IngestionRunRecord

if TYPE_CHECKING:
    from packages.pipelines.transformation_service import TransformationService

_logger = logging.getLogger("homelab_analytics.bank_references")

BANK_REFERENCES_DOMAIN = "bank_references"
#: OP's archive reference. Two references are only comparable within one kind:
#: another bank's file may count its rows 1, 2, 3.
OP_ARCHIVE_REFERENCE = "op_archive_reference"

BANK_REFERENCE_TABLE = "transaction_bank_reference"
BANK_REFERENCE_COLUMNS: list[tuple[str, str]] = [
    ("run_id", "VARCHAR NOT NULL"),
    ("row_number", "INTEGER NOT NULL"),
    ("reference_kind", "VARCHAR NOT NULL"),
    ("bank_reference", "VARCHAR NOT NULL"),
    # The transaction this row is, as ``fact_transaction_current`` names it.
    ("entity_key", "VARCHAR NOT NULL"),
    ("PRIMARY KEY", "(run_id, row_number)"),
]
BANK_REFERENCE_RUN_TABLE = "transaction_bank_reference_run"
BANK_REFERENCE_RUN_COLUMNS: list[tuple[str, str]] = [
    ("run_id", "VARCHAR PRIMARY KEY"),
    ("reference_count", "INTEGER NOT NULL"),
    ("read_at", "TIMESTAMPTZ NOT NULL"),
]
_REFERENCE_HEADER = {"booked_at", "account_id", "amount", "provider_transaction_ref"}


def ensure_bank_reference_storage(store: DuckDBStore) -> None:
    store.ensure_table(BANK_REFERENCE_TABLE, BANK_REFERENCE_COLUMNS)
    store.ensure_table(BANK_REFERENCE_RUN_TABLE, BANK_REFERENCE_RUN_COLUMNS)


def load_bank_references(
    store: DuckDBStore, rows: list[dict[str, Any]], *, run_id: str
) -> int:
    """Add one run's references. Loading a run again changes nothing."""
    with store.atomic():
        store.insert_rows_or_ignore(BANK_REFERENCE_TABLE, [{"run_id": run_id, **r} for r in rows])
        store.insert_rows_or_ignore(
            BANK_REFERENCE_RUN_TABLE,
            [{"run_id": run_id, "reference_count": len(rows), "read_at": datetime.now(UTC)}],
        )
    return len(rows)


def count_bank_references(store: DuckDBStore, *, run_id: str | None = None) -> int:
    return store.fetchall(
        f"SELECT COUNT(*) FROM {BANK_REFERENCE_TABLE} WHERE run_id = COALESCE(?, run_id)",
        [run_id],
    )[0][0]


def unread_runs(
    service: AccountTransactionService, read_run_ids: set[str]
) -> list[IngestionRunRecord]:
    """Runs in force whose rows carry a reference and that were not read yet."""
    return [
        run
        for run in runs_in_force(service.metadata_repository)
        if run.run_id not in read_run_ids and _REFERENCE_HEADER <= set(run.header)
    ]


def references_of(
    service: AccountTransactionService, run: IngestionRunRecord
) -> list[dict[str, Any]]:
    """What the kept file says; empty when it is not an export of a known bank."""
    manifest = read_run_manifest(service.blob_store, run.manifest_path)
    copy = manifest.get("canonical_path")
    if (
        copy
        and run.dataset_name == ACCOUNT_TRANSACTION_CONTRACT.dataset_name
        and not (manifest.get("context") or {}).get("column_mapping_id")
    ):
        # Only the conversion of a bank export writes such a copy, so it tells the
        # kind and the references even if the original was damaged since.
        rows = load_canonical_transactions_bytes(
            read_whole_copy(run, service.blob_store, copy)
        )
    else:
        stored = read_stored_files(run, service.blob_store)
        if stored.source is None:
            raise FileNotFoundError(run.run_id)
        if not is_op_export(stored.source):
            return []
        rows = stored.rows
    return [
        {
            "row_number": number,
            "reference_kind": OP_ARCHIVE_REFERENCE,
            "bank_reference": row.provider_transaction_ref,
            "entity_key": resolve_entity_key(
                {
                    "account_id": row.account_id,
                    "provider_transaction_ref": row.provider_transaction_ref,
                },
                BANK_TRANSACTION_IDENTITY_STRATEGY,
            ).entity_key,
        }
        for number, row in enumerate(rows)
        if row.provider_transaction_ref and row.account_id
    ]


def read_bank_references(
    service: AccountTransactionService, transformation_service: TransformationService
) -> tuple[list[str], list[str]]:
    """Read every run not read yet. Returns the run ids (read, unreadable).

    A file that cannot be read never fails an import: its transactions simply
    stay counted, and it is tried again next time.
    """
    known = {
        str(row[0])
        for row in transformation_service.store.fetchall(
            f"SELECT run_id FROM {BANK_REFERENCE_RUN_TABLE}"
        )
    }
    read: list[str] = []
    unreadable: list[str] = []
    for run in unread_runs(service, known):
        try:
            rows = references_of(service, run)
        except Exception:  # noqa: BLE001 - any storage backend; logged and retried
            _logger.warning(
                "kept file could not be read for references",
                extra={"run_id": run.run_id},
                exc_info=True,
            )
            unreadable.append(run.run_id)
            continue
        transformation_service.load_domain_rows(BANK_REFERENCES_DOMAIN, rows, run_id=run.run_id)
        read.append(run.run_id)
    return read, unreadable
