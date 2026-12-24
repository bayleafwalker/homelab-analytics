"""OP's current export layout imports with nothing but an account name."""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.domains.finance.pipelines import op_account_export as op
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


def test_a_bad_value_rejects_the_file_rather_than_dropping_the_row(tmp_path: Path) -> None:
    install = Install(tmp_path)
    response = _import(
        install.client(), SOURCE.replace(b"-3,20", b"three"), account_id=ACCOUNT
    )
    assert response.status_code == 400
    assert response.json()["run"]["passed"] is False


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
