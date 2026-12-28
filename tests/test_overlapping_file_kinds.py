"""An OP export and a plain CSV of one account and the same dates, by every route.

Either order: a booking in both counts once, one that is only in the second file
is added, and a file with a doubtful booking waits for a person, with nothing of
it counted. All data here is synthetic.
"""

from __future__ import annotations

import io
from datetime import date
from pathlib import Path

import pytest

from apps.worker.main import build_service, main
from packages.domains.finance.pipelines.account_transaction_service import (
    AccountTransactionService,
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
from tests.overlap_support import as_shared
from tests.test_saved_uploads import Install

SOURCE = (Path(__file__).parent / "fixtures" / "op_account_export_synthetic.csv").read_bytes()
ACCOUNT = "Household account"
FIRST, LAST = "2026-01-02", "2026-01-15"  # booking dates covered by SOURCE


#: A booking of SOURCE, as a plain file has it.
SAME = ("2026-01-05", "Example Cafe", "-12.50")


def plain(*days: str, account: str = ACCOUNT, same: str | None = None) -> bytes:
    """A booking of its own on each day; ``same`` adds SAME under that payee."""
    rows = "".join(f'{day},"{account}",Plain Shop,-7.00,EUR,plain row\n' for day in days)
    if same:
        rows += f'{SAME[0]},"{account}",{same},{SAME[2]},EUR,plain row\n'
    return ("booked_at,account_id,counterparty_name,amount,currency,description\n" + rows).encode()


def op_export(*days: str) -> bytes:
    """An OP export with one booking per day, references unique to the day."""
    header = SOURCE.split(b"\n", 1)[0] + b"\n"
    return header + b"".join(
        f"{day};{day};-1,00;162;PKORTTIMAKSU;Example Cafe;;;r;;{day}/SYN/X\n".encode()
        for day in days
    )


def counted(install: Install) -> int:
    """The bookings that count; the raw rows of every file stay stored."""
    return install.warehouse.fetchall("SELECT COUNT(*) FROM fact_transaction_current")[0][0]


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
            counted(self.install),
            self.client.get("/reports/monthly-cashflow").json()["rows"],
            sorted(run["run_id"] for run in runs if run["passed"]),
        )


PLAIN_ROUTES = ["upload", "upload-path", "configured-upload", "configured-path"]


def assert_accepted(response) -> None:
    assert response.status_code == 201, response.text
    assert response.json()["run"]["passed"], response.text


def assert_held(api: Api, send) -> str:
    before = api.state()
    response = send()
    assert response.status_code == 409, response.text
    run = response.json()["run"]
    assert (run["passed"], run["blocked_reason"]) == (False, "needs_answers")
    assert api.state() == before
    return run["run_id"]


@pytest.mark.parametrize("route", PLAIN_ROUTES)
@pytest.mark.parametrize("name", [ACCOUNT, "household account", "  HOUSEHOLD account  "])
@pytest.mark.parametrize("first", ["op", "plain"])
def test_each_booking_counts_once_in_either_order(
    tmp_path: Path, route: str, name: str, first: str
) -> None:
    api = Api(tmp_path)
    source = plain("2026-01-10", account=name, same=SAME[1])
    sends = [api.op, lambda: api.plain(route, source)]
    for send in sends if first == "op" else reversed(sends):
        assert_accepted(send())
    assert counted(api.install) == 6


@pytest.mark.parametrize("route", PLAIN_ROUTES)
def test_a_doubtful_plain_file_waits_for_a_person(tmp_path: Path, route: str) -> None:
    api = Api(tmp_path)
    assert_accepted(api.op())
    source = plain(same="Cafe Example Oy")
    run_id = assert_held(api, lambda: api.plain(route, source))
    # Trying again, or retrying what was recorded, books nothing either.
    assert_held(api, lambda: api.plain(route, source))
    # Whichever way it came, a person learns that it waits.
    [waiting] = api.client.get("/runs/overlaps").json()["waiting"]
    assert waiting["bookings"] == len(source.splitlines()) - 1
    before = api.state()
    api.client.post(f"/runs/{run_id}/retry")
    assert api.state() == before
    [(row, same)] = as_shared(api.client.get(f"/runs/{run_id}/overlap").json()).items()
    answers = {"answers": [{"row": row, "same_as": same}]}
    done = api.client.post(f"/runs/{run_id}/overlap", json=answers)
    assert done.status_code == 200, done.text
    assert counted(api.install) == 5


@pytest.mark.parametrize("route", PLAIN_ROUTES)
def test_a_doubtful_op_export_waits_for_a_person(tmp_path: Path, route: str) -> None:
    api = Api(tmp_path)
    assert_accepted(api.plain(route, plain(same="Cafe Example Oy")))
    run_id = assert_held(api, api.op)
    # Either of the export's two equal purchases may be the plain file's one.
    questions = api.client.get(f"/runs/{run_id}/overlap").json()["questions"]
    assert len(questions) == 2
    answers = [{"row": question["row"]["key"], "same_as": None} for question in questions]
    done = api.client.post(f"/runs/{run_id}/overlap", json={"answers": answers})
    assert done.status_code == 200, done.text
    assert counted(api.install) == 6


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
    assert counted(api.install) == 5 + len(days)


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
    assert counted(api.install) == 5 + len(days)


def test_an_overlapping_op_export_adds_only_new_rows(tmp_path: Path) -> None:
    api = Api(tmp_path)
    assert_accepted(api.op())
    later = SOURCE + op_export("2026-01-20").split(b"\n", 1)[1]
    assert_accepted(api.op(later))
    assert counted(api.install) == 6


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
def test_cli_and_inbox_hold_a_doubtful_file(tmp_path: Path, route: str) -> None:
    cli = Cli(tmp_path)
    cli.op()
    before = cli.booked()
    _, output = cli.send(route, plain(same="Cafe Example Oy"))
    assert cli.booked() == before
    assert list((tmp_path / "processed").glob("*")) == []
    assert "Nothing was imported yet" in cli.told(output)


@pytest.mark.parametrize("route", CLI_ROUTES)
def test_cli_and_inbox_take_what_is_clear(tmp_path: Path, route: str) -> None:
    cli = Cli(tmp_path)
    code, output = cli.send(route, plain("2026-01-10", same=SAME[1]))
    assert code == 0, output
    cli.op()
    assert len(cli.booked()) == 7  # Both files are kept as they are.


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


def test_a_held_inbox_file_does_not_block_the_next(tmp_path: Path) -> None:
    cli = Cli(tmp_path)
    cli.op()
    inbox = cli.settings.account_transactions_inbox_dir
    inbox.mkdir(parents=True, exist_ok=True)
    (inbox / "b-savings.csv").write_bytes(plain("2026-01-05", account="Savings"))
    code, output = cli.send("inbox", plain(same="Cafe Example Oy"))
    assert code == 0, output
    assert len(cli.booked()) == 6
    assert list(inbox.glob("*.csv")) == []
    [processed] = (tmp_path / "processed").glob("*")
    assert processed.name.endswith("b-savings.csv")


def test_folder_processing_by_the_service_refuses_op_without_an_account(tmp_path: Path) -> None:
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


def test_folder_processing_by_the_service_holds_a_doubtful_plain_file(tmp_path: Path) -> None:
    service = AccountTransactionService(
        tmp_path / "landing", RunMetadataRepository(tmp_path / "runs.db")
    )
    service.ingest_bytes(source_bytes=SOURCE, file_name="export.csv", account_id=ACCOUNT)
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    (inbox / "a-plain.csv").write_bytes(plain(same="Cafe Example Oy"))
    result = service.process_inbox(inbox, tmp_path / "done", tmp_path / "failed")
    assert (result.processed_files, result.rejected_files) == (0, 1)


CARD = (Path(__file__).parent / "fixtures" / "op_card_export_synthetic.csv").read_bytes()


@pytest.mark.parametrize("first", ["card", "plain"])
def test_a_card_export_and_a_plain_file_count_a_purchase_once(tmp_path: Path, first: str) -> None:
    install = Install(tmp_path)
    client = install.client()
    book = "2026-01-03,Card,Example Cafe,-9.00,EUR,\n"
    text = b"booked_at,account_id,counterparty_name,amount,currency,description\n" + book.encode()
    for source in (CARD, text) if first == "card" else (text, CARD):
        response = client.post(
            "/ingest/account-transactions",
            data={"account_id": "Card"},
            files={"file": ("file.csv", source, "text/csv")},
        )
        assert response.status_code == 201, response.text
    assert counted(install) == CARD.count(b"\n") - 1
