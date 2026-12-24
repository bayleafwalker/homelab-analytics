from __future__ import annotations

import json
from pathlib import Path

from packages.domains.finance.pipelines.account_transactions import (
    CanonicalTransaction,
    load_canonical_transactions_bytes,
)
from packages.domains.finance.pipelines.cashflow_analytics import (
    MonthlyCashflowSummary,
    summarize_monthly_cashflow,
)
from packages.domains.finance.pipelines.op_account_export import (
    ACCOUNT_REQUIRED_MESSAGE,
    convert_op_export,
    is_op_export,
)
from packages.pipelines.csv_validation import ColumnContract, ColumnType, DatasetContract
from packages.pipelines.run_context import RunControlContext
from packages.storage.blob import BlobStore, FilesystemBlobStore
from packages.storage.landing_service import LandingService
from packages.storage.run_metadata import (
    IngestionRunRecord,
    RunMetadataStore,
)

ACCOUNT_TRANSACTION_CONTRACT = DatasetContract(
    dataset_name="account_transactions",
    columns=(
        ColumnContract("booked_at", ColumnType.DATE),
        ColumnContract("account_id", ColumnType.STRING),
        ColumnContract("counterparty_name", ColumnType.STRING),
        ColumnContract("amount", ColumnType.DECIMAL),
        ColumnContract("currency", ColumnType.STRING),
        ColumnContract("description", ColumnType.STRING, required=False),
        # The bank's booking reference, where the source has one.
        ColumnContract("provider_transaction_ref", ColumnType.STRING, required=False),
    ),
    allow_extra_columns=False,
)


class UploadRefused(ValueError):
    """The upload cannot be imported as it is. Raised before anything lands."""


class AccountTransactionService:
    def __init__(
        self,
        landing_root: Path,
        metadata_repository: RunMetadataStore,
        blob_store: BlobStore | None = None,
    ) -> None:
        self.landing_root = landing_root
        self.metadata_repository = metadata_repository
        self.blob_store = blob_store or FilesystemBlobStore(landing_root)
        self.landing_service = LandingService(
            blob_store=self.blob_store,
            metadata_repository=self.metadata_repository,
        )

    def ingest_file(
        self,
        source_path: Path,
        source_name: str = "manual-upload",
        run_context: RunControlContext | None = None,
    ) -> IngestionRunRecord:
        return self.ingest_bytes(
            source_bytes=source_path.read_bytes(),
            file_name=source_path.name,
            source_name=source_name,
            run_context=run_context,
        )

    def ingest_bytes(
        self,
        *,
        source_bytes: bytes,
        file_name: str,
        source_name: str = "manual-upload",
        run_context: RunControlContext | None = None,
        account_id: str | None = None,
    ) -> IngestionRunRecord:
        canonical = None
        if is_op_export(source_bytes):
            if not (account_id or "").strip():
                raise UploadRefused(ACCOUNT_REQUIRED_MESSAGE)
            converted = convert_op_export(
                source_bytes, account_id=str(account_id).strip()
            )
            if converted.issues:
                # Never import part of a file: a dropped row is lost money.
                listed = ", ".join(
                    f"line {line}: {code.replace('_', ' ')}"
                    for code, line in converted.issues[:5]
                )
                raise UploadRefused(
                    f"Nothing was imported, because the file could not be read in full ({listed})."
                )
            canonical = converted.canonical_bytes
            self._refuse_conflicting_bookings(canonical)
        landing_result = self.landing_service.ingest_csv_bytes(
            validation_source_bytes=canonical,
            canonical_source_bytes=canonical,
            source_bytes=source_bytes,
            file_name=file_name,
            source_name=source_name,
            contract=ACCOUNT_TRANSACTION_CONTRACT,
            run_context=run_context,
        )
        return self.metadata_repository.get_run(landing_result.run_id)

    def _refuse_conflicting_bookings(self, canonical: bytes) -> None:
        """Refuse bookings that would be counted twice or silently ignored.

        The account is typed by hand, so a new spelling must not double them;
        a known reference with a new amount would otherwise be skipped. The amount is part of the match because the two sides of a transfer
        between own accounts may share a reference, with opposite signs.
        """
        try:
            incoming = load_canonical_transactions_bytes(canonical)
        except (ValueError, ArithmeticError):
            return  # Unreadable rows: landing validation rejects the file.
        if not incoming:
            return
        account = incoming[0].account_id
        booked: dict[str, set] = {}
        for row in incoming:
            booked.setdefault(row.provider_transaction_ref, set()).add(row.amount)
        first = min(row.booked_at for row in incoming)
        last = max(row.booked_at for row in incoming)
        unreferenced: set = set()
        # Every dataset: a configured import loads the same account facts.
        for run in self.metadata_repository.list_runs():
            for row in self._transactions_of(run):
                if (
                    not row.provider_transaction_ref
                    and row.account_id == account
                    and first <= row.booked_at <= last
                ):
                    unreferenced.add((row.booked_at, row.counterparty_name, row.amount))
                amounts = booked.get(row.provider_transaction_ref)
                if not row.provider_transaction_ref or amounts is None:
                    continue
                if row.account_id != account and row.amount in amounts:
                    raise UploadRefused(
                        "These bookings are already imported under the account "
                        f"'{row.account_id}'. Use that name."
                    )
                if row.account_id == account and row.amount not in amounts:
                    raise UploadRefused(
                        "Nothing was imported: a booking reference in this file is "
                        "already imported with a different amount."
                    )
        if unreferenced:
            # Nothing can tell whether these are the same bookings.
            raise UploadRefused(
                f"Nothing was imported: account '{account}' already has "
                f"{len(unreferenced)} bookings without a bank reference between "
                f"{first} and {last}, and importing this file could count them twice. "
                f"Export a period that starts after "
                f"{max(row[0] for row in unreferenced)} and upload that."
            )

    def _transactions_of(self, run: IngestionRunRecord) -> list[CanonicalTransaction]:
        """The run's account transactions; none if it holds something else."""
        try:
            rows = self.get_canonical_transactions(run.run_id)
        except (KeyError, ValueError, ArithmeticError, OSError):
            if run.dataset_name == ACCOUNT_TRANSACTION_CONTRACT.dataset_name:
                raise
            return []
        return rows

    def list_runs(self) -> list[IngestionRunRecord]:
        return self.metadata_repository.list_runs(
            dataset_name=ACCOUNT_TRANSACTION_CONTRACT.dataset_name
        )

    def get_run(self, run_id: str) -> IngestionRunRecord:
        return self.metadata_repository.get_run(run_id)

    def get_canonical_transactions(self, run_id: str) -> list[CanonicalTransaction]:
        run = self.get_run(run_id)
        if not run.passed:
            return []

        source_locator = run.raw_path
        manifest = json.loads(self.blob_store.read_bytes(run.manifest_path).decode("utf-8"))
        canonical_path = manifest.get("canonical_path")
        if canonical_path:
            source_locator = canonical_path

        source_bytes = self.blob_store.read_bytes(source_locator)
        return load_canonical_transactions_bytes(source_bytes)

    def get_monthly_cashflow(self, run_id: str) -> list[MonthlyCashflowSummary]:
        return summarize_monthly_cashflow(self.get_canonical_transactions(run_id))

    def process_inbox(
        self,
        inbox_dir: Path,
        processed_dir: Path,
        failed_dir: Path,
        source_name: str = "folder-watch",
    ):
        from packages.domains.finance.pipelines.account_transaction_inbox import (
            process_account_transaction_inbox,
        )
        return process_account_transaction_inbox(
            self,
            inbox_dir=inbox_dir,
            processed_dir=processed_dir,
            failed_dir=failed_dir,
            source_name=source_name,
        )
