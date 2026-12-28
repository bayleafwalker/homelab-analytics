"""OP's current export layout imports with nothing but an account name."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from packages.domains.finance.pipelines import op_account_export as op
from packages.domains.finance.pipelines.account_transaction_service import (
    ACCOUNT_TRANSACTION_CONTRACT,
    AccountTransactionService,
)
from packages.pipelines.transformation_facets import transactions as transactions_facet
from packages.pipelines.transformation_service import TransformationService
from packages.storage.run_metadata import RunMetadataRepository
from tests.overlap_support import as_shared
from tests.test_saved_uploads import Install, _facts

SOURCE = (Path(__file__).parent / "fixtures" / "op_account_export_synthetic.csv").read_bytes()
ACCOUNT = "Household account"


def _post(client, path: str, source: bytes = SOURCE, **data: str):
    return client.post(path, data=data, files={"file": ("export.csv", source, "text/csv")})


def _import(client, source: bytes = SOURCE, **data: str):
    return _post(client, "/ingest/account-transactions", source, **data)


def test_dry_run_recognises_the_file_and_shows_count_and_dates(tmp_path: Path) -> None:
    client = Install(tmp_path).client()
    detection = _post(client, "/ingest/detect-source").json()["detection"]
    assert detection["candidate"]["upload_path"] == "/upload/account-transactions"
    assert detection["candidate"]["needs_account"] is True
    preview = _post(
        client, "/ingest/dry-run", upload_path="/upload/account-transactions"
    ).json()["preview"]
    assert preview["ready"] is True, preview["issues"]
    assert preview["row_count"] == 5
    assert preview["date_range"] == {"start": "2026-01-02", "end": "2026-01-15"}


def test_import_on_an_empty_install_fills_the_reports(tmp_path: Path) -> None:
    install = Install(tmp_path)
    client = install.client()
    response = _import(client, account_id=ACCOUNT)
    assert response.status_code == 201, response.text
    # Two equal payments on one day are two bookings.
    assert _facts(install) == 5
    [month] = client.get("/reports/monthly-cashflow").json()["rows"]
    assert float(month["income"]) == 2500.0
    assert float(month["expense"]) == pytest.approx(118.10)
    assert month["transaction_count"] == 5
    names = {
        row[0]
        for row in install.warehouse.fetchall("SELECT counterparty_name FROM fact_transaction")
    }
    assert "PALVELUMAKSU" in names and "Example Äänekoski Oy" in names

    assert _import(client, account_id=ACCOUNT).status_code == 409
    # A later export that overlaps adds only what is new.
    overlap = SOURCE + (
        b"2026-01-20;2026-01-20;-1,00;162;PKORTTIMAKSU;Example Cafe;;;r;;20260120/SYN/0006\n"
    )
    assert _import(client, overlap, account_id=ACCOUNT).status_code == 201
    assert _facts(install) == 6


def test_a_second_account_name_cannot_double_the_bookings(tmp_path: Path) -> None:
    install = Install(tmp_path)
    client = install.client()
    assert _import(client, account_id=ACCOUNT).status_code == 201
    # The same file under another name is refused, naming the account it is under.
    assert _import(client, account_id="Houshold account").status_code == 400
    # A later, overlapping export under another name is refused by name.
    later = SOURCE + (
        b"2026-01-20;2026-01-20;-1,00;162;PKORTTIMAKSU;Example Cafe;;;r;;20260120/SYN/0006\n"
    )
    response = _import(client, later, account_id="Houshold account")
    assert response.status_code == 400
    assert f"'{ACCOUNT}'" in response.json()["detail"]
    assert _facts(install) == 5

    # The other side of a transfer shares a reference, not the amount.
    other_side = SOURCE.split(b"\n", 1)[0] + (
        b"\n2026-01-15;2026-01-15;89,90;106;TILISIIRTO;Own account;;;r;;20260115/SYN/0005\n"
    )
    assert _import(client, other_side, account_id="Savings").status_code == 201
    assert _facts(install) == 6


def test_rows_from_another_format_in_the_same_period_count_once(tmp_path: Path) -> None:
    install = Install(tmp_path)
    client = install.client()
    plain = (
        "booked_at,account_id,counterparty_name,amount,currency\n"
        f"2026-01-05,{ACCOUNT},Example Cafe,-12.50,EUR\n"
    ).encode()
    assert _import(client, plain).status_code == 201
    # The export has the purchase twice, and one row can't show which one it is, if any.
    held = _import(client, account_id=ACCOUNT)
    assert held.status_code == 409
    page = f"/runs/{held.json()['run']['run_id']}/overlap"
    shared = as_shared(client.get(page).json())
    answers = [{"row": row, "same_as": same} for row, same in shared.items()]
    assert client.post(page, json={"answers": answers}).status_code == 200
    counted = "SELECT COUNT(*) FROM fact_transaction_current"
    assert install.warehouse.fetchall(counted) == [(5,)]
    assert _import(client, account_id="Savings").status_code == 400  # same reference
    assert install.warehouse.fetchall(counted) == [(5,)]


def test_rows_imported_under_another_dataset_count_too(tmp_path: Path) -> None:
    service = AccountTransactionService(
        tmp_path / "landing", RunMetadataRepository(tmp_path / "r.db")
    )
    plain = (
        "booked_at,account_id,counterparty_name,amount,currency\n"
        f"2026-01-05,{ACCOUNT},Cafe Example Oy,-12.50,EUR\n"
    ).encode()
    service.landing_service.ingest_csv_bytes(
        source_bytes=plain,
        file_name="bank.csv",
        source_name="configured",
        contract=replace(ACCOUNT_TRANSACTION_CONTRACT, dataset_name="other_bank"),
    )
    run = service.ingest_bytes(source_bytes=SOURCE, file_name="export.csv", account_id=ACCOUNT)
    assert [issue.code for issue in run.issues] == ["needs_answers"]


def test_the_original_file_is_kept(tmp_path: Path) -> None:
    client = Install(tmp_path).client()
    run = _import(client, account_id=ACCOUNT).json()["run"]
    assert (tmp_path / "landing" / run["raw_path"]).read_bytes() == SOURCE


def test_retrying_a_finished_import_asks_for_the_file_again(tmp_path: Path) -> None:
    install = Install(tmp_path)
    client = install.client()
    run = _import(client, account_id=ACCOUNT).json()["run"]
    response = client.post(f"/runs/{run['run_id']}/retry")
    assert response.status_code == 400
    assert "upload the file" in response.json()["detail"]
    assert _facts(install) == 5


def test_the_account_is_asked_for(tmp_path: Path) -> None:
    response = _import(Install(tmp_path).client())
    assert response.status_code == 400
    assert response.json()["detail"] == op.ACCOUNT_REQUIRED_MESSAGE


@pytest.mark.parametrize(
    "source",
    [
        b"\xef\xbb\xbf" + SOURCE,
        SOURCE.decode("utf-8").replace("\n", "\r\n").encode("latin-1"),
        SOURCE.replace(b"2026-01-02;2026-01-02", b"02.01.2026;2.1.2026").replace(
            b"-89,90", "\u221289,90".encode()
        ),
    ],
    ids=["bom", "latin-1", "finnish-dates-and-minus"],
)
def test_encodings_dates_and_signs(tmp_path: Path, source: bytes) -> None:
    install = Install(tmp_path)
    response = _import(install.client(), source, account_id=ACCOUNT)
    assert response.status_code == 201, response.text
    assert _facts(install) == 5


_HEADER = SOURCE.split(b"\n", 1)[0] + b"\n"


@pytest.mark.parametrize(
    ("source", "code"),
    [
        (SOURCE.replace(b"-3,20", b"three"), "invalid decimal"),
        (SOURCE.replace(b"-3,20", b"-1,234.56"), "invalid decimal"),
        (SOURCE.replace(b"-3,20", b"-1.234"), "invalid decimal"),
        (SOURCE.replace(b";PKORTTIMAKSU;", b';"PKORTTIMAKSU;', 1), "unreadable file"),
        (SOURCE.replace(b";ref-2;;", b";ref-2;a;b;"), "column count mismatch"),
        (SOURCE.replace(b"20260105/SYN/A003", b""), "missing reference"),
        (SOURCE.replace(b"20260105/SYN/A003", b"20260105/SYN/A002"), "duplicate reference"),
        (_HEADER, "no rows"),
        # Stray quotes around two rows would merge them into one.
        (
            SOURCE.replace(b"ref-2;;", b'ref-2;"a;').replace(b"ref-3;;", b'ref-3;b";'),
            "line break in value",
        ),
    ],
    ids=["word", "thousands", "dot", "open-quote", "extra-column", "no-ref", "same-ref", "empty", "merged"],
)
def test_a_file_that_cannot_be_read_in_full_imports_nothing(
    tmp_path: Path, source: bytes, code: str
) -> None:
    install = Install(tmp_path)
    client = install.client()
    response = _import(client, source, account_id=ACCOUNT)
    assert response.status_code == 400, response.text
    assert code in response.json()["detail"]
    assert client.get("/runs").json()["runs"] == []
    preview = _post(
        client, "/ingest/dry-run", source, upload_path="/upload/account-transactions"
    ).json()["preview"]
    assert preview["ready"] is False


def test_a_changed_amount_for_a_known_reference_is_refused(tmp_path: Path) -> None:
    install = Install(tmp_path)
    client = install.client()
    assert _import(client, account_id=ACCOUNT).status_code == 201
    response = _import(client, SOURCE.replace(b"-89,90", b"-99,90"), account_id=ACCOUNT)
    assert response.status_code == 400
    assert "different amount" in response.json()["detail"]


@pytest.mark.parametrize("stop_at", ["reconcile", "refresh"])
def test_a_restart_inside_the_import_is_finished_by_a_repeat(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, stop_at: str
) -> None:
    def stop(*args: object, **kwargs: object) -> None:
        raise RuntimeError("stopped")

    install = Install(tmp_path)
    with monkeypatch.context() as patched:
        if stop_at == "reconcile":
            patched.setattr(transactions_facet, "recompute_transactions", stop)
        else:
            patched.setattr(TransformationService, "refresh_publications", stop)
        response = _import(install.client(), account_id=ACCOUNT)
        assert response.status_code == 500
    client = install.client()
    assert _import(client, account_id=ACCOUNT).status_code == 201
    [month] = client.get("/reports/monthly-cashflow").json()["rows"]
    assert month["transaction_count"] == 5
    assert float(month["expense"]) == pytest.approx(118.10)


def test_an_export_in_the_inbox_does_not_block_the_files_after_it(tmp_path: Path) -> None:
    service = AccountTransactionService(tmp_path / "landing", RunMetadataRepository(tmp_path / "r.db"))
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    (inbox / "a-export.csv").write_bytes(SOURCE)
    (inbox / "b-plain.csv").write_bytes(
        b"booked_at,account_id,counterparty_name,amount,currency\n2026-01-02,A,B,1.00,EUR\n"
    )
    result = service.process_inbox(inbox, tmp_path / "done", tmp_path / "failed")
    assert (result.processed_files, result.rejected_files) == (1, 1)


def test_another_kind_of_file_gets_one_sentence(tmp_path: Path) -> None:
    other = b"Date;Text;Value;Balance;Note\n1;2;3;4;5\n6;7\n"
    client = Install(tmp_path).client()
    preview = _post(
        client, "/ingest/dry-run", other, upload_path="/upload/account-transactions"
    ).json()["preview"]
    assert [issue["code"] for issue in preview["issues"]] == ["unrecognised_format"]
    run = _import(client, other).json()["run"]
    assert [issue["code"] for issue in run["issues"]] == ["unrecognised_format"]


def test_local_dry_run_prints_counts_and_codes_only(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "export.csv"
    path.write_bytes(SOURCE)
    assert op.main([str(path)]) == 0
    output = capsys.readouterr().out
    assert "rows=5" in output and "would_import=yes" in output
    assert "Example" not in output and "2026" not in output


CARD = (Path(__file__).parent / "fixtures" / "op_card_export_synthetic.csv").read_bytes()


def test_the_card_export_is_recognised_and_asks_for_the_account(tmp_path: Path) -> None:
    client = Install(tmp_path).client()
    detection = _post(client, "/ingest/detect-source", CARD).json()["detection"]
    assert detection["candidate"]["upload_path"] == "/upload/account-transactions"
    assert detection["candidate"]["needs_account"] is True
    preview = _post(
        client, "/ingest/dry-run", CARD, upload_path="/upload/account-transactions"
    ).json()["preview"]
    assert preview["ready"] is True, preview["issues"]
    assert preview["row_count"] == 6
    assert preview["date_range"] == {"start": "2026-01-03", "end": "2026-01-28"}


def test_card_purchases_are_spending_beside_the_account_export(tmp_path: Path) -> None:
    install = Install(tmp_path)
    client = install.client()
    assert _import(client, account_id=ACCOUNT).status_code == 201
    response = _import(client, CARD, account_id="Card")
    assert response.status_code == 201, response.text
    assert _facts(install) == 11
    rows = dict(
        install.warehouse.fetchall(
            "SELECT counterparty_name, SUM(amount) FROM fact_transaction "
            "WHERE account_id = 'Card' GROUP BY counterparty_name"
        )
    )
    # Money out names the payee, money in the payer; the bank's text fills a gap.
    assert {name: float(total) for name, total in rows.items()} == {
        "Example Cafe": -9.0,
        "Example Books": -19.8,
        "OSTO": -24.99,
        "Example Shop": 24.99,
        "Example Holder": 100.0,
    }
    assert _import(client, CARD, account_id="Card").status_code == 409


@pytest.mark.parametrize(
    "old, new, code",
    [
        (b";-9;EUR;OSTO", b";-9;SEK;OSTO", "not_in_euros"),
        (b";-9;EUR;OSTO", b";-9;1;OSTO", "not_in_euros"),
        (b";-9;EUR;OSTO", b";-9;;OSTO", "not_in_euros"),
        (b";-9.9;EUR;OSTO;Ex", b";-9,9;EUR;OSTO;Ex", "invalid_decimal"),
        (b";-24.99;EUR;", b";-24.999;EUR;", "invalid_decimal"),
        (b";20260128000006", b";", "missing_reference"),
    ],
)
def test_a_card_row_that_cannot_be_read_refuses_the_whole_file(
    tmp_path: Path, old: bytes, new: bytes, code: str
) -> None:
    assert CARD.count(old) == 1
    source = CARD.replace(old, new)
    converted = op.convert_op_export(source, account_id="Card")
    assert code in {issue for issue, _ in converted.issues}
    install = Install(tmp_path)
    assert _import(install.client(), source, account_id="Card").status_code == 400
    assert _facts(install) == 0


def test_euro_in_any_case_is_accepted_and_the_refusal_names_the_line(tmp_path: Path) -> None:
    client = Install(tmp_path).client()
    refused = _import(client, CARD.replace(b";-9;EUR;", b";-9;SEK;"), account_id="Card")
    assert refused.status_code == 400
    assert "line 2: not in euros" in refused.text
    lower = CARD.replace(b";-9;EUR;", b";-9; eur ;")
    assert _import(client, lower, account_id="Card").status_code == 201


def test_local_dry_run_names_an_unexpected_currency(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "card.csv"
    path.write_bytes(CARD)
    assert op.main([str(path)], ACCOUNT_TRANSACTION_CONTRACT) == 0
    assert "Example" not in capsys.readouterr().out
    path.write_bytes(CARD.replace(b";-9;EUR;OSTO", b";-9;SEK;OSTO"))
    assert op.main([str(path)], ACCOUNT_TRANSACTION_CONTRACT) == 1
    out = capsys.readouterr().out
    assert "distinct_currencies=['EUR', 'SEK']" in out and "Example" not in out
