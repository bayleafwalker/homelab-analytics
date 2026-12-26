"""Which days of which account are known: one table per rule."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, datetime
from zoneinfo import ZoneInfo

import pytest

from packages.domains.finance.pipelines.almanac_coverage import (
    ROWS,
    STATED,
    FileRows,
    Period,
    coverage,
    day_state,
    file_period,
    stated_period,
)
from packages.shared.household_time import local_date

D = date.fromisoformat


#: The landing day of a file whose test is not about it.
_LATE = "2027-06-01"


def _rows(run: str | None, first: str, last: str, account: str = "Current") -> FileRows:
    return FileRows(run, account.lower(), account, D(first), D(last), None, D(_LATE))


def _file(name: str, landed: str) -> tuple[str, str]:
    return name, landed


def _named(row: FileRows, file: tuple[str, str]) -> FileRows:
    return replace(row, stated=stated_period(file[0]), landed=D(file[1]))


def _with(rows: list[FileRows], files: dict[str, tuple[str, str]]) -> list[FileRows]:
    return [_named(r, files[r.run_id]) if r.run_id in files else r for r in rows]


def _period(start: str, end: str, basis: str) -> Period:
    return Period(D(start), D(end), basis)


@pytest.mark.parametrize(
    ("name", "period"),
    [
        ("tapahtumat20260101-20260131.csv", ("2026-01-01", "2026-01-31")),
        ("20251215-20260114.CSV", ("2025-12-15", "2026-01-14")),
        ("x_20260301-20260301.csv", ("2026-03-01", "2026-03-01")),
        ("export.csv", None),
        ("tapahtumat20260101-20261301.csv", None),
        ("tapahtumat20260131-20260101.csv", None),
        ("tapahtumat20260101-20260131.json", None),
        ("account120260101-20260131.csv", None),
        ("20260101-20260131-notes.csv", None),
    ],
)
def test_period_in_the_file_name(name: str, period: tuple[str, str] | None) -> None:
    assert stated_period(name) == (None if period is None else (D(period[0]), D(period[1])))


_JAN = "a20260101-20260131.csv"


@pytest.mark.parametrize(
    ("rows", "name", "landed", "expected"),
    [
        # Days without rows at either end count.
        (("2026-01-05", "2026-01-20"), _JAN, "2026-02-03", ("2026-01-01", "2026-01-31", STATED)),
        # A row outside the stated period: the name is not believed.
        (("2025-12-31", "2026-01-20"), _JAN, "2026-02-03", ("2025-12-31", "2026-01-20", ROWS)),
        (("2026-01-05", "2026-02-01"), _JAN, "2026-02-03", ("2026-01-05", "2026-02-01", ROWS)),
        # Landed on the last stated day: up to the day before, whatever its rows say.
        (("2026-01-05", "2026-01-20"), _JAN, "2026-01-31", ("2026-01-01", "2026-01-30", STATED)),
        (("2026-01-05", "2026-01-31"), _JAN, "2026-01-31", ("2026-01-01", "2026-01-30", STATED)),
        # The end is later than the landing day: not stated.
        (("2026-01-05", "2026-01-20"), _JAN, "2026-01-30", ("2026-01-05", "2026-01-20", ROWS)),
        (("2026-01-05", "2026-01-20"), "export.csv", "2026-02-03",
         ("2026-01-05", "2026-01-20", ROWS)),
        # A booking dated ahead shows nothing about the days it has not seen.
        (("2026-01-05", "2027-01-31"), "export.csv", "2026-02-03",
         ("2026-01-05", "2026-02-02", ROWS)),
        (("2026-01-05", "2026-02-03"), "export.csv", "2026-02-03",
         ("2026-01-05", "2026-02-02", ROWS)),
        (("2026-02-03", "2027-01-31"), "export.csv", "2026-02-03", None),
        # Five years can be stated; longer is more likely a typed year.
        (("2025-01-05", "2025-01-20"), "a20210101-20251231.csv", "2026-02-03",
         ("2021-01-01", "2025-12-31", STATED)),
        (("2025-01-05", "2025-01-20"), "a20210101-20260101.csv", "2026-02-03",
         ("2025-01-05", "2025-01-20", ROWS)),
    ],
)
def test_period_of_one_file(
    rows: tuple[str, str], name: str, landed: str, expected: tuple[str, str, str] | None
) -> None:
    found = file_period(D(rows[0]), D(rows[1]), stated_period(name), D(landed))
    assert found == (None if expected is None else _period(*expected))


def _periods(
    rows: list[FileRows], files: dict[str, tuple[str, str]]
) -> dict[str, list[Period]]:
    return {a.name: list(a.periods) for a in coverage(_with(rows, files))}


def test_a_file_with_several_accounts_stops_before_its_landing_day_too() -> None:
    rows = [_rows("1", "2026-01-05", "2027-01-10"), _rows("1", "2026-03-01", "2026-03-02", "Joint")]
    assert _periods(rows, {"1": _file("a.csv", "2026-02-01")}) == {
        "Current": [_period("2026-01-05", "2026-01-31", ROWS)],
        # Known on no day, and still an account of the household.
        "Joint": [],
    }


@pytest.mark.parametrize(
    ("rows", "files", "expected"),
    [
        pytest.param(
            [_rows("1", "2026-01-02", "2026-01-30"), _rows("2", "2026-02-05", "2026-02-20")],
            {},
            [_period("2026-01-02", "2026-01-30", ROWS), _period("2026-02-05", "2026-02-20", ROWS)],
            id="a gap between files stays a gap",
        ),
        pytest.param(
            [_rows("1", "2026-01-02", "2026-01-31"), _rows("2", "2026-02-01", "2026-02-20")],
            {},
            [_period("2026-01-02", "2026-02-20", ROWS)],
            id="adjacent periods join",
        ),
        pytest.param(
            [_rows("1", "2026-01-02", "2026-01-20"), _rows("2", "2026-01-10", "2026-02-20")],
            {"1": _file(_JAN, "2026-02-03")},
            [_period("2026-01-01", "2026-02-20", ROWS)],
            id="the piece that sets the end names the basis: rows",
        ),
        pytest.param(
            [_rows("1", "2026-01-02", "2026-01-20"), _rows("2", "2026-01-10", "2026-01-31")],
            {"1": _file(_JAN, "2026-02-03")},
            [_period("2026-01-01", "2026-01-31", STATED)],
            id="same end: stated",
        ),
        pytest.param(
            [_rows("1", "2025-12-20", "2025-12-30"), _rows("2", "2026-01-02", "2026-01-10")],
            {
                "1": _file("a20251201-20251231.csv", "2026-01-15"),
                "2": _file("a20260101-20260114.csv", "2026-01-15"),
            },
            [_period("2025-12-01", "2026-01-14", STATED)],
            id="over the year change",
        ),
        pytest.param(
            [_rows("1", "2026-03-27", "2026-03-28"), _rows("2", "2026-03-30", "2026-03-31")],
            {
                "1": _file("a20260301-20260329.csv", "2026-04-01"),
                "2": _file("a20260330-20260331.csv", "2026-04-01"),
            },
            [_period("2026-03-01", "2026-03-31", STATED)],
            id="spring clock change",
        ),
        pytest.param(
            [
                _rows("1", "2026-01-05", "2026-01-10"),
                _rows("1", "2026-01-12", "2026-01-25", "Joint"),
            ],
            {"1": _file(_JAN, "2026-02-03")},
            [_period("2026-01-05", "2026-01-10", ROWS)],
            id="several accounts in a file: rows of each",
        ),
    ],
)
def test_periods_join(
    rows: list[FileRows], files: dict[str, tuple[str, str]], expected: list[Period]
) -> None:
    assert _periods(rows, files)["Current"] == expected


def test_a_file_in_several_currencies_is_one_account() -> None:
    rows = [_rows("1", "2026-01-05", "2026-01-10"), _rows("1", "2026-01-08", "2026-01-20")]
    assert _periods(rows, {"1": _file(_JAN, "2026-02-03")}) == {
        "Current": [_period("2026-01-01", "2026-01-31", STATED)]
    }


def test_another_case_or_spacing_is_the_same_account() -> None:
    rows = [
        FileRows("1", "joint account", "joint  account", D("2026-01-01"), D("2026-01-05"),
                 None, D(_LATE)),
        FileRows("2", "joint account", "Joint Account", D("2026-01-06"), D("2026-01-09"),
                 None, D(_LATE)),
    ]
    assert [(a.name, len(a.periods)) for a in coverage(rows)] == [("Joint Account", 1)]


def _household() -> list:
    """Current to 18 Dec, Joint to 30 Nov, Savings to 19 Dec (HANDOVER 8)."""
    return coverage(
        [
            _rows("1", "2026-01-01", "2026-12-18"),
            _rows("2", "2026-01-01", "2026-11-30", "Joint"),
            _rows("3", "2026-01-01", "2026-12-19", "Savings"),
        ]
    )


@pytest.mark.parametrize(
    ("day", "state", "missing"),
    [
        ("2026-11-30", "known", []),
        ("2026-12-01", "some", ["Joint"]),
        ("2026-12-18", "some", ["Joint"]),
        ("2026-12-19", "some", ["Current", "Joint"]),
        ("2026-12-20", "none", ["Current", "Joint", "Savings"]),
        ("2026-12-26", "none", ["Current", "Joint", "Savings"]),
        ("2026-12-27", "later", []),
        ("2025-12-31", "none", ["Current", "Joint", "Savings"]),
    ],
)
def test_day_states(day: str, state: str, missing: list[str]) -> None:
    found, absent = day_state(_household(), D(day), D("2026-12-26"))
    assert (found, [m.account for m in absent]) == (state, missing)


def test_a_missing_account_says_until_and_from_when_it_is_known() -> None:
    accounts = coverage(
        [
            _rows("1", "2026-01-01", "2026-01-10"),
            _rows("2", "2026-02-01", "2026-02-10"),
            _rows("3", "2026-01-01", "2026-03-01", "Joint"),
        ]
    )
    _, (gap,) = day_state(accounts, D("2026-01-20"), D("2026-12-26"))
    assert (gap.known_to, gap.known_to_basis, gap.known_from) == (
        D("2026-01-10"), ROWS, D("2026-02-01"),
    )
    _, (ended,) = day_state(accounts, D("2026-02-20"), D("2026-12-26"))
    assert (ended.known_to, ended.known_from) == (D("2026-02-10"), None)


def test_the_landing_day_is_never_known() -> None:
    today = D("2026-01-31")
    stated = coverage(_with([_rows("1", "2026-01-05", "2026-01-20")], {"1": (_JAN, "2026-01-31")}))
    by_rows = coverage(_with([_rows("1", "2026-01-05", "2026-01-31")], {"1": ("a", "2026-01-31")}))
    for accounts in (stated, by_rows):
        assert day_state(accounts, today, today)[0] == "none"
        assert day_state(accounts, D("2026-01-30"), today)[0] == "known"


def test_no_account_means_nothing_is_known() -> None:
    assert day_state([], D("2026-01-01"), D("2026-12-26")) == ("none", [])


@pytest.mark.parametrize(
    ("landed_utc", "end"),
    [
        # 23:30 UTC on 30 January is already 31 January in Helsinki.
        ("2026-01-30T23:30:00+00:00", "2026-01-30"),
        # Either side of midnight there.
        ("2026-01-31T21:59:00+00:00", "2026-01-30"),
        ("2026-01-31T22:00:00+00:00", "2026-01-31"),
    ],
)
def test_the_landing_day_is_the_households(landed_utc: str, end: str) -> None:
    landed = local_date(datetime.fromisoformat(landed_utc), ZoneInfo("Europe/Helsinki"))
    period = file_period(D("2026-01-05"), D("2026-01-20"), stated_period(_JAN), landed)
    assert period.end == D(end)
