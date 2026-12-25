from __future__ import annotations

import hashlib
import json
from contextlib import nullcontext
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from packages.pipelines.account_overlap import (
    books_accounts,
    overlap_refusal,
    unbookable_reason,
)
from packages.pipelines.csv_validation import (
    DatasetContract,
    ValidationIssue,
    ValidationResult,
    validate_csv_text,
)
from packages.pipelines.file_format import normalize_to_csv_bytes
from packages.pipelines.import_origin import ImportOrigin, current_origin
from packages.pipelines.run_context import RunControlContext
from packages.storage.blob import BlobStore
from packages.storage.change_record import ChangeRequest
from packages.storage.run_metadata import (
    IngestionRunCreate,
    IngestionRunRecord,
    IngestionRunStatus,
    RunMetadataStore,
)


@dataclass(frozen=True)
class LandingRunResult:
    run_id: str
    raw_path: str
    manifest_path: str
    canonical_path: str | None
    sha256: str
    validation: ValidationResult


class LandingService:
    def __init__(
        self,
        blob_store: BlobStore,
        metadata_repository: RunMetadataStore | None = None,
    ) -> None:
        self.blob_store = blob_store
        self.metadata_repository = metadata_repository

    def ingest_csv_file(
        self,
        source_path: Path,
        source_name: str,
        contract: DatasetContract,
        run_context: RunControlContext | None = None,
    ) -> LandingRunResult:
        source_bytes = source_path.read_bytes()
        return self.ingest_csv_bytes(
            source_bytes=source_bytes,
            file_name=source_path.name,
            source_name=source_name,
            contract=contract,
            run_context=run_context,
        )

    def ingest_csv_bytes(
        self,
        source_bytes: bytes,
        file_name: str,
        source_name: str,
        contract: DatasetContract,
        validation_source_bytes: bytes | None = None,
        canonical_source_bytes: bytes | None = None,
        run_context: RunControlContext | None = None,
    ) -> LandingRunResult:
        normalized_bytes = (
            normalize_to_csv_bytes(source_bytes, file_name)
            if validation_source_bytes is None
            else validation_source_bytes
        )
        return self.ingest_raw_bytes(
            source_bytes=source_bytes,
            file_name=file_name,
            source_name=source_name,
            contract=contract,
            validation_source_bytes=normalized_bytes,
            canonical_source_bytes=canonical_source_bytes,
            run_context=run_context,
        )

    def ingest_raw_bytes(
        self,
        source_bytes: bytes,
        file_name: str,
        source_name: str,
        contract: DatasetContract,
        validation_source_bytes: bytes,
        canonical_source_bytes: bytes | None = None,
        run_context: RunControlContext | None = None,
    ) -> LandingRunResult:
        # Keep the original bytes for archiving while validating a normalized
        # projection. This is used by JSON-backed connectors that still land
        # immutable raw evidence.
        source_text = validation_source_bytes.decode("utf-8")
        validation = validate_csv_text(source_text, contract)

        books = books_accounts(validation.header)
        booking_bytes = (
            source_bytes if canonical_source_bytes is None else canonical_source_bytes
        )
        if books and validation.passed:
            reason = unbookable_reason(booking_bytes)
            if reason is not None:
                validation = _with_issue(validation, "unbookable_file", reason)

        # Here, because it loads the run store first.
        from packages.pipelines.imported_files import file_kind

        kind = None if books else file_kind(validation.header)
        if kind is not None and validation.passed:
            conflict = _conflicting_rows(kind, booking_bytes)
            if conflict is not None:
                validation = _with_issue(validation, "conflicting_rows", conflict)

        # Checking and recording are one step for every process on this store.
        with self.blob_store.lock() if books or kind else nullcontext():
            return self._record(
                source_bytes=source_bytes,
                file_name=file_name,
                source_name=source_name,
                contract=contract,
                validation=validation,
                canonical_source_bytes=canonical_source_bytes,
                booking_bytes=booking_bytes,
                run_context=run_context,
            )

    def _record(
        self,
        *,
        source_bytes: bytes,
        file_name: str,
        source_name: str,
        contract: DatasetContract,
        validation: ValidationResult,
        canonical_source_bytes: bytes | None,
        booking_bytes: bytes,
        run_context: RunControlContext | None,
    ) -> LandingRunResult:
        # Here, because importing it loads the run store first.
        from packages.pipelines.imported_files import file_kind
        from packages.pipelines.runs_in_force import (
            IMPORT,
            find_run_in_force,
            find_taken_back_run,
        )

        run_id = uuid4().hex
        origin = current_origin()
        blocked_by: str | None = None
        landed_at = datetime.now(UTC)
        run_prefix = "/".join(
            [
                contract.dataset_name,
                landed_at.strftime("%Y"),
                landed_at.strftime("%m"),
                landed_at.strftime("%d"),
                run_id,
            ]
        )

        raw_path = self.blob_store.write_bytes(
            f"{run_prefix}/{file_name}",
            source_bytes,
        )
        canonical_path = None
        if canonical_source_bytes is not None:
            canonical_path = self.blob_store.write_bytes(
                f"{run_prefix}/canonical.csv",
                canonical_source_bytes,
            )

        sha256 = hashlib.sha256(source_bytes).hexdigest()

        if (
            self.metadata_repository is not None
            and (run_context is None or run_context.retry_of_run_id is None)
        ):
            existing_run = find_run_in_force(
                self.metadata_repository, sha256, contract.dataset_name
            )
            if existing_run is not None:
                validation = _with_issue(
                    validation,
                    "duplicate_file",
                    _already_imported(
                        existing_run,
                        books_accounts(existing_run.header)
                        or file_kind(existing_run.header) is not None,
                    ),
                )
                blocked_by = existing_run.run_id
            elif origin.automatic and (
                skipped := find_taken_back_run(
                    self.metadata_repository, sha256, contract.dataset_name
                )
            ):
                # Otherwise the mistake would return by itself.
                validation = _with_issue(
                    validation,
                    "taken_back_file",
                    f"Skipped: {skipped.file_name} was taken back. To count it again, "
                    "open that import and bring it back.",
                )
                blocked_by = skipped.run_id

        # Every route that books account transactions lands here.
        if self.metadata_repository is not None and validation.passed:
            refusal = overlap_refusal(
                source_bytes,
                booking_bytes,
                validation.header,
                self.metadata_repository,
                self.blob_store,
            )
            if refusal is not None:
                validation = _with_issue(validation, "overlapping_account_period", refusal.message)
                blocked_by = refusal.run_id

        manifest: dict[str, Any] = {
            "run_id": run_id,
            "source_name": source_name,
            "dataset_name": contract.dataset_name,
            "landed_at": landed_at.isoformat(),
            "raw_path": raw_path,
            "canonical_path": canonical_path,
            "file_name": file_name,
            "sha256": sha256,
            "row_count": validation.row_count,
            "header": validation.header,
            "passed": validation.passed,
            "issues": [asdict(issue) for issue in validation.issues],
        }
        if blocked_by is not None:
            manifest["blocked_by_run_id"] = blocked_by
        if run_context is not None:
            manifest["context"] = run_context.as_manifest_dict()
        manifest_path = self.blob_store.write_bytes(
            f"{run_prefix}/manifest.json",
            f"{json.dumps(manifest, indent=2)}\n".encode("utf-8"),
        )

        if self.metadata_repository is not None:
            self.metadata_repository.create_run(
                IngestionRunCreate(
                    run_id=run_id,
                    source_name=source_name,
                    dataset_name=contract.dataset_name,
                    file_name=file_name,
                    raw_path=raw_path,
                    manifest_path=manifest_path,
                    sha256=sha256,
                    row_count=validation.row_count,
                    header=tuple(validation.header),
                    status=(
                        IngestionRunStatus.LANDED
                        if validation.passed
                        else IngestionRunStatus.REJECTED
                    ),
                    passed=validation.passed,
                    issues=tuple(validation.issues),
                )
            )
            # Who imported it. Without this record it counts all the same.
            if validation.passed and (
                origin != ImportOrigin()
                or books_accounts(validation.header)
                or file_kind(validation.header) is not None
            ):
                self.metadata_repository.record_change(
                    ChangeRequest(
                        target_kind=IMPORT,
                        target_id=run_id,
                        value={"in_force": True},
                        actor=origin.actor,
                        request_id=f"landed:{run_id}",
                    )
                )

        return LandingRunResult(
            run_id=run_id,
            raw_path=raw_path,
            manifest_path=manifest_path,
            canonical_path=canonical_path,
            sha256=sha256,
            validation=validation,
        )


def _conflicting_rows(kind: Any, source: bytes) -> str | None:
    from packages.pipelines.imported_files import conflict_message, repeated_rows

    try:
        conflicts, _ = repeated_rows(kind, source)
    except (ArithmeticError, KeyError, ValueError):
        return None  # Loading it says what is wrong.
    return conflict_message(conflicts) if conflicts else None


def _already_imported(run: IngestionRunRecord, can_be_taken_back: bool) -> str:
    day = f"{run.created_at.day} {run.created_at:%b %Y}"
    message = f"This file is already imported: {run.file_name}, on {day}."
    if can_be_taken_back:
        message += " If that import was the mistake, take it back and upload the file again."
    return message


def _with_issue(validation: ValidationResult, code: str, message: str) -> ValidationResult:
    return ValidationResult(
        header=validation.header,
        row_count=validation.row_count,
        issues=[*validation.issues, ValidationIssue(code=code, message=message)],
    )
