"""A file too long to import between two health checks is refused before it is saved."""

from __future__ import annotations

import io
import json
from pathlib import Path
from zipfile import ZipFile

import pytest
from openpyxl import Workbook

from apps.api import support
from tests.test_saved_uploads import FIXTURES, UPLOADS, Install, _upload


@pytest.mark.parametrize("kind", sorted(UPLOADS))
def test_a_file_over_the_row_limit_is_refused_and_not_saved(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, kind: str
) -> None:
    client = Install(tmp_path).client()
    rows = len((FIXTURES / UPLOADS[kind][1]).read_bytes().splitlines()) - 1
    monkeypatch.setattr(support, "_MAX_UPLOAD_ROWS", rows - 1)
    refused = _upload(client, kind)
    assert refused.status_code == 413
    assert f"{rows} rows; one upload can have {rows - 1}. Split it" in refused.json()["detail"]
    assert client.get("/runs").json()["runs"] == []

    monkeypatch.setattr(support, "_MAX_UPLOAD_ROWS", rows)
    assert _upload(client, kind).status_code == 201


def _xlsx(rows: int) -> bytes:
    book = Workbook()
    for number in range(rows + 1):
        book.active.append([f"r{number}", number])
    file = io.BytesIO()
    book.save(file)
    return file.getvalue()


def _cut_sheet() -> bytes:
    file = io.BytesIO()
    with ZipFile(io.BytesIO(_xlsx(5))) as whole, ZipFile(file, "w") as cut:
        for name in whole.namelist():
            data = whole.read(name)
            cut.writestr(name, data[: len(data) // 2] if "sheet1" in name else data)
    return file.getvalue()


@pytest.mark.parametrize(
    ("name", "source", "rows"),
    [
        ("plain.csv", b"a,b\n1,2\n3,4", 2),
        ("windows.csv", b"a,b\r\r\n1,2\r\r\n3,4\r\r\n", 2),
        ("old-mac.csv", b"a,b\r1,2\r3,4\r", 2),
        ("blank.csv", b"\xef\xbb\xbfa,b\n1,2\n\n , \n,\n\n", 1),
        ("quoted.csv", b'a,b\n1,"two\nlines"\n3,"x\n\ny"\n', 2),
        ("bank.csv", b'"d";"p";"m"\n1;"Shop,";""\n2;"Shop,";"x,"\n3;"a\nb";"c"\n;;\n', 3),
        ("tabs.csv", b"a\tb\n1\t2,\n", 1),
        ("empty.csv", b"", 0),
        ("header.csv", b"a,b\n", 0),
        ("latin.csv", "a,b\nä,ö\n".encode("latin-1"), 1),
        ("indented.json", json.dumps([{"a": 1, "b": 2}] * 3, indent=2).encode(), 3),
        ("one-line.json", json.dumps([{"a": 1, "b": 2}] * 3).encode(), 3),
        ("broken.json", b"{", 0),
        ("table.xlsx", _xlsx(5), 5),
        ("broken.xlsx", b"no table\n" * 9, 0),
        ("cut-sheet.xlsx", _cut_sheet(), 0),
    ],
    # By name only: a workbook's bytes hold the time, so they differ between test workers.
    ids=lambda value: value if isinstance(value, str) else "",
)
def test_rows_are_counted_as_the_import_reads_them(name: str, source: bytes, rows: int) -> None:
    assert support._count_rows(source, name) == rows
