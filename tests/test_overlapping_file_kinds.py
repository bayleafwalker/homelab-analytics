"""An OP export and a plain CSV never both cover one account on the same dates.

Either upload order, every route that lands account transactions: the second
file is refused, because otherwise its bookings count twice. The covered period
of an OP export runs from its first to its last booking date, inclusive.
All data here is synthetic.
"""

from __future__ import annotations

import io
import re
from datetime import date
from pathlib import Path

import pytest

from apps.worker.main import build_service, main
from packages.domains.finance.pipelines.account_transaction_service import (
    AccountTransactionService,
    UploadRefused,
)
from packages.domains.finance.pipelines.bootstrap_account_transaction_watch import (
    LEGACY_ACCOUNT_TRANSACTION_WATCH_SOURCE_ASSET_ID as ASSET_ID,
)
from packages.domains.finance.pipelines.bootstrap_account_transaction_watch import (
    ensure_account_transaction_watch_definition,
)
from packages.shared.settings import AppSettings
from packages.storage.ingestion_config import IngestionConfigRepository
from packages.storage.run_metadata import RunMetadataRepository
from tests.test_saved_uploads import Install, _facts

SOURCE = (Path(__file__).parent / "fixtures" / "op_account_export_synthetic.csv").read_bytes()
ACCOUNT = "Household account"
FIRST, LAST = "2026-01-02", "2026-01-15"  # booking dates covered by SOURCE


def plain(*days: str, account: str = ACCOUNT) -> bytes:
    rows = "".join(f'{day},"{account}",Plain Shop,-7.00,EUR,plain row\n' for day in days)
    return ("booked_at,account_id,counterparty_name,amount,currency,description\n" + rows).encode()


def op_export(*days: str) -> bytes:
    """An OP export with one booking per day, references unique to the day."""
    header = SOURCE.split(b"\n", 1)[0] + b"\n"
    return header + b"".join(
        f"{day};{day};-1,00;162;PKORTTIMAKSU;Example Cafe;;;r;;{day}/SYN/X\n".encode()
        for day in days
    )


def assert_names_account_and_period(message: str, *, both_bounds: bool = False) -> None:
    assert ACCOUNT.casefold() in message.casefold(), message
    if both_bounds:
        assert FIRST in message and LAST in message, message
        return
    found = re.findall(r"\d{4}-\d{2}-\d{2}", message)
    assert any(FIRST <= day <= LAST for day in found), message


# -- API ----------------------------------------------------------------------


class Api:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.install = Install(root)
        self.client = self.install.client()
        ensure_account_transaction_watch_definition(
            IngestionConfigRepository(root / "config.db"),
            source_path=str(root / "inbox"),
            processed_path=str(root / "processed"),
            failed_path=str(root / "failed"),
            poll_interval_seconds=30,
        )

    def op(self, source: bytes = SOURCE, account: str = ACCOUNT):
        return self.client.post(
            "/ingest/account-transactions",
            data={"account_id": account},
            files={"file": ("export.csv", source, "text/csv")},
        )

    def plain(self, route: str, source: bytes):
        if route.endswith("-path"):
            path = self.root / "plain.csv"
            path.write_bytes(source)
            body = {"source_path": str(path)}
            if route == "configured-path":
                return self.client.post(
                    "/ingest/configured-csv", json={**body, "source_asset_id": ASSET_ID}
                )
            return self.client.post("/ingest/account-transactions", json=body)
        files = {"file": ("plain.csv", source, "text/csv")}
        if route == "configured-upload":
            return self.client.post(
                "/ingest/configured-csv", data={"source_asset_id": ASSET_ID}, files=files
            )
        return self.client.post("/ingest/account-transactions", files=files)

    def state(self) -> tuple:
        """Booked facts, monthly figures and the runs that hold bookings."""
        runs = self.client.get("/runs").json()["runs"]
        return (
            _facts(self.install),
            self.client.get("/reports/monthly-cashflow").json()["rows"],
            sorted(run["run_id"] for run in runs if run["passed"]),
        )


PLAIN_ROUTES = ["upload", "upload-path", "configured-upload", "configured-path"]


def assert_accepted(response) -> None:
    assert response.status_code == 201, response.text
    assert response.json()["run"]["passed"], response.text


def assert_refused(api: Api, send, *, both_bounds: bool = False) -> None:
    before = api.state()
    response = send()
    accepted = response.status_code < 300 and response.json()["run"]["passed"]
    assert not accepted, f"accepted: {response.text}"
    assert response.status_code < 500, response.text
    assert api.state() == before
    assert_names_account_and_period(response.text, both_bounds=both_bounds)


@pytest.mark.parametrize("route", PLAIN_ROUTES)
def test_plain_after_op_is_refused(tmp_path: Path, route: str) -> None:
    api = Api(tmp_path)
    assert_accepted(api.op())
    source = plain(FIRST, "2026-01-05", LAST)
    assert_refused(api, lambda: api.plain(route, source), both_bounds=True)
    # Trying again, or retrying whatever was recorded, books nothing either.
    before = api.state()
    assert_refused(api, lambda: api.plain(route, source), both_bounds=True)
    for run in api.client.get("/runs").json()["runs"]:
        if not run["passed"]:
            api.client.post(f"/runs/{run['run_id']}/retry")
    assert api.state() == before


@pytest.mark.parametrize("route", PLAIN_ROUTES)
def test_op_after_plain_is_refused(tmp_path: Path, route: str) -> None:
    api = Api(tmp_path)
    assert_accepted(api.plain(route, plain(FIRST, LAST)))
    assert_refused(api, api.op)


@pytest.mark.parametrize("route", PLAIN_ROUTES)
@pytest.mark.parametrize(
    "days",
    [
        (FIRST,),
        (LAST,),
        ("2026-01-10",),  # no OP booking that day, still inside the period
        ("2025-12-30", FIRST),
        (LAST, "2026-01-20"),
    ],
    ids=["first-day", "last-day", "quiet-day", "straddles-start", "straddles-end"],
)
def test_any_day_of_the_covered_period_is_refused_after_op(
    tmp_path: Path, route: str, days: tuple[str, ...]
) -> None:
    api = Api(tmp_path)
    assert_accepted(api.op())
    assert_refused(api, lambda: api.plain(route, plain(*days)))


@pytest.mark.parametrize("day", [FIRST, LAST, "2026-01-10"])
def test_any_day_of_the_covered_period_is_refused_before_op(tmp_path: Path, day: str) -> None:
    api = Api(tmp_path)
    assert_accepted(api.plain("upload", plain(day)))
    assert_refused(api, api.op)


OTHER_NAMES = ["household account", "HOUSEHOLD ACCOUNT", "  Household account  "]


@pytest.mark.parametrize("route", PLAIN_ROUTES)
@pytest.mark.parametrize("name", OTHER_NAMES, ids=["lower", "upper", "spaces"])
def test_plain_after_op_under_the_same_name_written_differently(
    tmp_path: Path, route: str, name: str
) -> None:
    api = Api(tmp_path)
    assert_accepted(api.op())
    assert_refused(api, lambda: api.plain(route, plain("2026-01-05", account=name)))


@pytest.mark.parametrize("name", OTHER_NAMES, ids=["lower", "upper", "spaces"])
@pytest.mark.parametrize("first", ["plain", "op"])
def test_op_after_plain_under_the_same_name_written_differently(
    tmp_path: Path, name: str, first: str
) -> None:
    """``first`` says which file carries the unusual spelling."""
    api = Api(tmp_path)
    plain_name, op_name = (name, ACCOUNT) if first == "plain" else (ACCOUNT, name)
    assert_accepted(api.plain("upload", plain("2026-01-05", account=plain_name)))
    assert_refused(api, lambda: api.op(account=op_name))


@pytest.mark.parametrize("route", PLAIN_ROUTES)
@pytest.mark.parametrize(
    ("account", "days"),
    [
        ("Savings", (FIRST, "2026-01-05", LAST)),
        (ACCOUNT, ("2026-01-01",)),
        (ACCOUNT, ("2026-01-16",)),
    ],
    ids=["other-account", "day-before", "day-after"],
)
def test_plain_outside_what_the_op_export_covers_is_accepted(
    tmp_path: Path, route: str, account: str, days: tuple[str, ...]
) -> None:
    api = Api(tmp_path)
    assert_accepted(api.op())
    assert_accepted(api.plain(route, plain(*days, account=account)))
    assert _facts(api.install) == 5 + len(days)


@pytest.mark.parametrize(
    ("account", "days"),
    [("Savings", (FIRST, LAST)), (ACCOUNT, ("2026-01-01",)), (ACCOUNT, ("2026-01-16",))],
    ids=["other-account", "day-before", "day-after"],
)
def test_op_is_accepted_beside_plain_rows_it_does_not_cover(
    tmp_path: Path, account: str, days: tuple[str, ...]
) -> None:
    api = Api(tmp_path)
    assert_accepted(api.plain("upload", plain(*days, account=account)))
    assert_accepted(api.op())
    assert _facts(api.install) == 5 + len(days)


def test_an_overlapping_op_export_adds_only_new_rows(tmp_path: Path) -> None:
    api = Api(tmp_path)
    assert_accepted(api.op())
    later = SOURCE + op_export("2026-01-20").split(b"\n", 1)[1]
    assert_accepted(api.op(later))
    assert _facts(api.install) == 6
    # The later export extends the covered period for plain files.
    before = api.state()
    response = api.plain("upload", plain("2026-01-20"))
    assert response.status_code == 400, response.text
    assert api.state() == before


def test_the_gap_between_two_op_exports_is_not_covered(tmp_path: Path) -> None:
    api = Api(tmp_path)
    assert_accepted(api.op())
    assert_accepted(api.op(op_export("2026-03-02", "2026-03-10")))
    assert_accepted(api.plain("upload", plain("2026-02-01")))


def test_plain_after_plain_is_as_before(tmp_path: Path) -> None:
    api = Api(tmp_path)
    assert_accepted(api.plain("upload", plain("2026-01-05")))
    assert_accepted(api.plain("upload", plain("2026-01-05", "2026-01-06")))


# -- Worker CLI and inbox -----------------------------------------------------


class Cli:
    def __init__(self, root: Path) -> None:
        self.settings = AppSettings(
            data_dir=root,
            landing_root=root / "landing",
            metadata_database_path=root / "metadata" / "runs.db",
            account_transactions_inbox_dir=root / "inbox",
            processed_files_dir=root / "processed",
            failed_files_dir=root / "failed",
            api_host="127.0.0.1",
            api_port=8080,
            web_host="127.0.0.1",
            web_port=8081,
            worker_poll_interval_seconds=30,
        )
        self.root = root
        ensure_account_transaction_watch_definition(
            IngestionConfigRepository(self.settings.resolved_config_database_path),
            source_path=str(root / "inbox"),
            processed_path=str(root / "processed"),
            failed_path=str(root / "failed"),
            poll_interval_seconds=30,
        )

    @property
    def service(self) -> AccountTransactionService:
        return build_service(self.settings)

    def op(self) -> None:
        self.service.ingest_bytes(source_bytes=SOURCE, file_name="export.csv", account_id=ACCOUNT)

    def run(self, *argv: str) -> tuple[int, str]:
        out, err = io.StringIO(), io.StringIO()
        code = main(list(argv), stdout=out, stderr=err, settings=self.settings)
        return code, out.getvalue() + err.getvalue()

    def send(self, route: str, source: bytes) -> tuple[int, str]:
        if route == "inbox":
            inbox = self.settings.account_transactions_inbox_dir
            inbox.mkdir(parents=True, exist_ok=True)
            (inbox / "a-plain.csv").write_bytes(source)
            return self.run("process-account-transactions-inbox")
        path = self.root / "plain.csv"
        path.write_bytes(source)
        if route == "ingest-configured-csv":
            return self.run(route, str(path), "--source-asset-id", ASSET_ID)
        return self.run(route, str(path))

    def booked(self) -> list[tuple[str, date, str]]:
        service = self.service
        return sorted(
            (row.account_id, row.booked_at, str(row.amount))
            for run in service.metadata_repository.list_runs()
            for row in service.get_canonical_transactions(run.run_id)
        )

    def told(self, output: str) -> str:
        """What the user can read: command output and recorded run issues."""
        runs = self.service.metadata_repository.list_runs()
        return output + " ".join(issue.message for run in runs for issue in run.issues)


CLI_ROUTES = ["ingest-account-transactions", "ingest-configured-csv", "inbox"]


@pytest.mark.parametrize("route", CLI_ROUTES)
@pytest.mark.parametrize(
    "account", [ACCOUNT, "  HOUSEHOLD account "], ids=["same-name", "written-differently"]
)
def test_cli_and_inbox_refuse_plain_after_op(tmp_path: Path, route: str, account: str) -> None:
    cli = Cli(tmp_path)
    cli.op()
    before = cli.booked()
    _, output = cli.send(route, plain(FIRST, "2026-01-05", LAST, account=account))
    assert cli.booked() == before
    assert list((tmp_path / "processed").glob("*")) == []
    assert_names_account_and_period(cli.told(output), both_bounds=True)


@pytest.mark.parametrize("route", CLI_ROUTES)
def test_cli_and_inbox_plain_first_then_op_is_refused(tmp_path: Path, route: str) -> None:
    cli = Cli(tmp_path)
    code, output = cli.send(route, plain("2026-01-05"))
    assert code == 0, output
    before = cli.booked()
    assert len(before) == 1
    with pytest.raises(UploadRefused) as refused:
        cli.op()
    assert cli.booked() == before
    assert_names_account_and_period(str(refused.value))


@pytest.mark.parametrize("route", CLI_ROUTES)
@pytest.mark.parametrize(
    ("account", "day"),
    [("Savings", "2026-01-05"), (ACCOUNT, "2026-01-16")],
    ids=["other-account", "day-after"],
)
def test_cli_and_inbox_accept_what_op_does_not_cover(
    tmp_path: Path, route: str, account: str, day: str
) -> None:
    cli = Cli(tmp_path)
    cli.op()
    code, output = cli.send(route, plain(day, account=account))
    assert code == 0, output
    assert len(cli.booked()) == 6


def test_a_refused_inbox_file_does_not_block_the_next(tmp_path: Path) -> None:
    cli = Cli(tmp_path)
    cli.op()
    inbox = cli.settings.account_transactions_inbox_dir
    inbox.mkdir(parents=True, exist_ok=True)
    (inbox / "b-savings.csv").write_bytes(plain("2026-01-05", account="Savings"))
    code, output = cli.send("inbox", plain("2026-01-05"))
    assert code == 0, output
    assert len(cli.booked()) == 6
    assert list(inbox.glob("*.csv")) == []
    [processed] = (tmp_path / "processed").glob("*")
    assert processed.name.endswith("b-savings.csv")


def test_folder_processing_by_the_service_refuses_op_after_plain(tmp_path: Path) -> None:
    service = AccountTransactionService(
        tmp_path / "landing", RunMetadataRepository(tmp_path / "runs.db")
    )
    service.ingest_bytes(source_bytes=plain("2026-01-05"), file_name="plain.csv")
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    # The folder reader has no account name, so an OP export is never landed.
    (inbox / "a-export.csv").write_bytes(SOURCE)
    result = service.process_inbox(inbox, tmp_path / "done", tmp_path / "failed")
    assert (result.processed_files, result.rejected_files) == (0, 1)


def test_folder_processing_by_the_service_refuses_plain_after_op(tmp_path: Path) -> None:
    service = AccountTransactionService(
        tmp_path / "landing", RunMetadataRepository(tmp_path / "runs.db")
    )
    service.ingest_bytes(source_bytes=SOURCE, file_name="export.csv", account_id=ACCOUNT)
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    (inbox / "a-plain.csv").write_bytes(plain("2026-01-05"))
    result = service.process_inbox(inbox, tmp_path / "done", tmp_path / "failed")
    assert (result.processed_files, result.rejected_files) == (0, 1)


CARD = (Path(__file__).parent / "fixtures" / "op_card_export_synthetic.csv").read_bytes()


def test_a_card_export_and_a_plain_file_never_both_count(tmp_path: Path) -> None:
    def send(client, source: bytes):
        return client.post(
            "/ingest/account-transactions",
            data={"account_id": "Card"},
            files={"file": ("export.csv", source, "text/csv")},
        )

    for name, first, second in (
        ("card-first", CARD, plain("2026-01-09", account="Card")),
        ("plain-first", plain("2026-01-09", account="Card"), CARD),
    ):
        install = Install(tmp_path / name)
        client = install.client()
        assert send(client, first).status_code == 201
        booked = _facts(install)
        assert send(client, second).status_code >= 400, name
        assert _facts(install) == booked
