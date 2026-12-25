import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from packages.pipelines.csv_validation import (
    ColumnContract,
    ColumnType,
    DatasetContract,
)
from packages.pipelines.run_context import RunControlContext
from packages.storage.blob import FilesystemBlobStore
from packages.storage.landing_service import LandingService
from packages.storage.run_metadata import IngestionRunStatus, RunMetadataRepository

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"


ACCOUNT_TRANSACTION_CONTRACT = DatasetContract(
    dataset_name="account_transactions",
    columns=(
        ColumnContract("booked_at", ColumnType.DATE),
        ColumnContract("account_id", ColumnType.STRING),
        ColumnContract("counterparty_name", ColumnType.STRING),
        ColumnContract("amount", ColumnType.DECIMAL),
        ColumnContract("currency", ColumnType.STRING),
        ColumnContract("description", ColumnType.STRING, required=False),
    ),
    allow_extra_columns=False,
)

CARD_TRANSACTION_CONTRACT = DatasetContract(
    dataset_name="card_transactions",
    columns=ACCOUNT_TRANSACTION_CONTRACT.columns,
    allow_extra_columns=ACCOUNT_TRANSACTION_CONTRACT.allow_extra_columns,
)


class LandingServiceTests(unittest.TestCase):
    def test_landing_service_uses_blob_store_and_metadata_store(self) -> None:
        with TemporaryDirectory() as temp_dir:
            temp_root = Path(temp_dir)
            blob_store = FilesystemBlobStore(temp_root / "landing")
            metadata_repository = RunMetadataRepository(temp_root / "runs.db")
            service = LandingService(blob_store, metadata_repository)

            result = service.ingest_csv_file(
                source_path=FIXTURES / "account_transactions_valid.csv",
                source_name="manual-upload",
                contract=ACCOUNT_TRANSACTION_CONTRACT,
            )

            self.assertTrue(Path(result.raw_path).is_file())
            self.assertTrue(Path(result.manifest_path).is_file())
            self.assertEqual(
                b"booked_at,account_id,counterparty_name,amount,currency,description\n"
                b"2026-01-02,CHK-001,Electric Utility,-84.15,EUR,Monthly bill\n"
                b"2026-01-03,CHK-001,Employer,2450.00,EUR,Salary\n",
                blob_store.read_bytes(result.raw_path),
            )

            manifest = json.loads(Path(result.manifest_path).read_text())
            persisted = metadata_repository.get_run(result.run_id)
            self.assertEqual("manual-upload", manifest["source_name"])
            self.assertEqual(IngestionRunStatus.LANDED, persisted.status)

    def test_duplicate_file_is_rejected_with_duplicate_file_issue(self) -> None:
        with TemporaryDirectory() as temp_dir:
            temp_root = Path(temp_dir)
            blob_store = FilesystemBlobStore(temp_root / "landing")
            metadata_repository = RunMetadataRepository(temp_root / "runs.db")
            service = LandingService(blob_store, metadata_repository)

            first = service.ingest_csv_file(
                source_path=FIXTURES / "account_transactions_valid.csv",
                source_name="first-upload",
                contract=ACCOUNT_TRANSACTION_CONTRACT,
            )
            self.assertTrue(first.validation.passed)

            second = service.ingest_csv_file(
                source_path=FIXTURES / "account_transactions_valid.csv",
                source_name="second-upload",
                contract=ACCOUNT_TRANSACTION_CONTRACT,
            )

            self.assertFalse(second.validation.passed)
            issue_codes = [i.code for i in second.validation.issues]
            self.assertIn("duplicate_file", issue_codes)
            duplicate_issue = next(
                i for i in second.validation.issues if i.code == "duplicate_file"
            )
            self.assertIn("account_transactions_valid.csv", duplicate_issue.message)
            self.assertIn("take it back", duplicate_issue.message)
            manifest = json.loads(Path(second.manifest_path).read_text())
            self.assertEqual(first.run_id, manifest["blocked_by_run_id"])

    def test_duplicate_detection_ignores_previously_rejected_files(self) -> None:
        with TemporaryDirectory() as temp_dir:
            temp_root = Path(temp_dir)
            blob_store = FilesystemBlobStore(temp_root / "landing")
            metadata_repository = RunMetadataRepository(temp_root / "runs.db")
            service = LandingService(blob_store, metadata_repository)

            # Land an invalid file — stored as REJECTED
            first = service.ingest_csv_file(
                source_path=FIXTURES / "account_transactions_missing_column.csv",
                source_name="first-upload",
                contract=ACCOUNT_TRANSACTION_CONTRACT,
            )
            self.assertFalse(first.validation.passed)

            # Landing the same bytes again must NOT inject a duplicate_file issue
            second = service.ingest_csv_file(
                source_path=FIXTURES / "account_transactions_missing_column.csv",
                source_name="second-upload",
                contract=ACCOUNT_TRANSACTION_CONTRACT,
            )
            issue_codes = [i.code for i in second.validation.issues]
            self.assertNotIn("duplicate_file", issue_codes)

    def test_duplicate_detection_is_scoped_to_dataset(self) -> None:
        with TemporaryDirectory() as temp_dir:
            temp_root = Path(temp_dir)
            blob_store = FilesystemBlobStore(temp_root / "landing")
            metadata_repository = RunMetadataRepository(temp_root / "runs.db")
            service = LandingService(blob_store, metadata_repository)

            first = service.ingest_csv_file(
                source_path=FIXTURES / "account_transactions_valid.csv",
                source_name="account-upload",
                contract=ACCOUNT_TRANSACTION_CONTRACT,
            )
            self.assertTrue(first.validation.passed)

            second = service.ingest_csv_file(
                source_path=FIXTURES / "account_transactions_valid.csv",
                source_name="card-upload",
                contract=CARD_TRANSACTION_CONTRACT,
            )

            self.assertTrue(second.validation.passed)
            self.assertNotIn(
                "duplicate_file",
                [issue.code for issue in second.validation.issues],
            )

    def test_retry_context_is_persisted_and_bypasses_duplicate_detection(self) -> None:
        with TemporaryDirectory() as temp_dir:
            temp_root = Path(temp_dir)
            blob_store = FilesystemBlobStore(temp_root / "landing")
            metadata_repository = RunMetadataRepository(temp_root / "runs.db")
            service = LandingService(blob_store, metadata_repository)

            first = service.ingest_csv_file(
                source_path=FIXTURES / "account_transactions_valid.csv",
                source_name="manual-upload",
                contract=ACCOUNT_TRANSACTION_CONTRACT,
            )
            second = service.ingest_csv_file(
                source_path=FIXTURES / "account_transactions_valid.csv",
                source_name="manual-upload",
                contract=ACCOUNT_TRANSACTION_CONTRACT,
                run_context=RunControlContext(retry_of_run_id=first.run_id),
            )

            self.assertTrue(second.validation.passed)
            self.assertNotIn(
                "duplicate_file",
                [issue.code for issue in second.validation.issues],
            )
            manifest = json.loads(Path(second.manifest_path).read_text())
            self.assertEqual(first.run_id, manifest["context"]["retry_of_run_id"])

    def test_ingest_raw_bytes_preserves_original_payload(self) -> None:
        with TemporaryDirectory() as temp_dir:
            temp_root = Path(temp_dir)
            blob_store = FilesystemBlobStore(temp_root / "landing")
            metadata_repository = RunMetadataRepository(temp_root / "runs.db")
            service = LandingService(blob_store, metadata_repository)

            result = service.ingest_raw_bytes(
                source_bytes=b'{"source":"home-assistant"}',
                file_name="home-assistant.json",
                source_name="raw-json-upload",
                contract=ACCOUNT_TRANSACTION_CONTRACT,
                validation_source_bytes=(
                    b"booked_at,account_id,counterparty_name,amount,currency,description\n"
                    b"2026-01-02,CHK-001,Electric Utility,-84.15,EUR,Monthly bill\n"
                    b"2026-01-03,CHK-001,Employer,2450.00,EUR,Salary\n"
                ),
                canonical_source_bytes=(
                    b"booked_at,account_id,counterparty_name,amount,currency,description\n"
                    b"2026-01-02,CHK-001,Electric Utility,-84.15,EUR,Monthly bill\n"
                    b"2026-01-03,CHK-001,Employer,2450.00,EUR,Salary\n"
                ),
            )

            self.assertEqual(
                b'{"source":"home-assistant"}',
                blob_store.read_bytes(result.raw_path),
            )
            self.assertTrue(Path(result.canonical_path).is_file())
            self.assertTrue(result.validation.passed)


if __name__ == "__main__":
    unittest.main()
