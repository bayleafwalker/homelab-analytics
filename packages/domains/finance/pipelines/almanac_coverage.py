"""Which days are known, per account. Pure functions.

A day, month or total is never empty or complete while an account is missing,
so nothing here claims more than a file showed. No file shows the day it arrived
on, which was not over yet, or any day after it.
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta

STATED = "stated"
ROWS = "rows"

KNOWN = "known"
SOME = "some"
NONE = "none"
LATER = "later"

_ONE_DAY = timedelta(days=1)
#: The bank's exports say their period only here: ...YYYYMMDD-YYYYMMDD.csv
_STATED_NAME = re.compile(r"(?<![0-9])([0-9]{8})-([0-9]{8})\.csv$", re.IGNORECASE)
#: A longer stated period is more likely a mistyped year than a long export.
_LONGEST_YEARS = 5


@dataclass(frozen=True)
class FileRows:
    """The first and last day of one account in one loaded file."""

    run_id: str | None
    account_key: str
    account_id: str
    first_row: date
    last_row: date
    #: The period in the file's name, if it states one.
    stated: tuple[date, date] | None
    #: The day the file arrived, on the household clock.
    landed: date


@dataclass(frozen=True)
class Period:
    start: date
    end: date
    #: STATED: the file says so. ROWS: known up to its last row.
    basis: str


@dataclass(frozen=True)
class Account:
    key: str
    name: str
    periods: tuple[Period, ...]


@dataclass(frozen=True)
class Missing:
    account: str
    #: The last known day before the one asked about, if any.
    known_to: date | None
    known_to_basis: str | None
    #: The first known day after it, if any.
    known_from: date | None


def stated_period(file_name: str) -> tuple[date, date] | None:
    found = _STATED_NAME.search(file_name)
    if found is None:
        return None
    try:
        first, last = (datetime.strptime(part, "%Y%m%d").date() for part in found.groups())
    except ValueError:
        return None
    if first > last or _years_on(first, _LONGEST_YEARS) <= last:
        return None
    return first, last


def _years_on(day: date, years: int) -> date:
    try:
        return day.replace(year=day.year + years)
    except ValueError:  # 29 February.
        return date(day.year + years, 3, 1)


def file_period(
    first_row: date, last_row: date, stated: tuple[date, date] | None, landed: date
) -> Period | None:
    """What one file of one account covers: nothing from its landing day on."""
    latest = landed - _ONE_DAY
    if stated:
        start, end = stated
        if start <= first_row and last_row <= end and end <= landed and start <= latest:
            return Period(start, min(end, latest), STATED)
    if first_row > latest:
        return None
    return Period(first_row, min(last_row, latest), ROWS)


def join_periods(periods: Iterable[Period]) -> tuple[Period, ...]:
    """Overlapping and adjacent periods as one, with the basis that sets its end."""
    joined: list[Period] = []
    for period in sorted(periods, key=lambda p: (p.start, p.end)):
        if joined and period.start <= joined[-1].end + _ONE_DAY:
            last = joined[-1]
            later = (period.end, period.basis == STATED) > (last.end, last.basis == STATED)
            top = period if later else last
            joined[-1] = Period(last.start, top.end, top.basis)
        else:
            joined.append(period)
    return tuple(joined)


def coverage(rows: Iterable[FileRows]) -> list[Account]:
    """The known periods of every account that has rows, by name.

    A file with several accounts states nothing about any one of them.
    """
    #: The landing day tells rows without a run id apart.
    files: dict[tuple[str | None, date, str], FileRows] = {}
    spelled: dict[str, tuple[date, str]] = {}
    for row in rows:
        key = (row.run_id, row.landed, row.account_key)
        seen = files.get(key, row)
        files[key] = replace(
            seen,
            first_row=min(seen.first_row, row.first_row),
            last_row=max(seen.last_row, row.last_row),
        )
        newest = (row.last_row, row.account_id)
        spelled[row.account_key] = max(spelled.get(row.account_key, newest), newest)

    accounts_in: dict[tuple[str | None, date], int] = defaultdict(int)
    for run_id, landed, _ in files:
        accounts_in[run_id, landed] += 1

    periods: dict[str, list[Period]] = {key: [] for key in spelled}
    for (run_id, landed, account), file in files.items():
        stated = file.stated if run_id and accounts_in[run_id, landed] == 1 else None
        period = file_period(file.first_row, file.last_row, stated, file.landed)
        if period:
            periods[account].append(period)
    return sorted(
        (Account(key, spelled[key][1], join_periods(found)) for key, found in periods.items()),
        key=lambda account: (account.name.casefold(), account.key),
    )


def knows(account: Account, day: date) -> bool:
    return any(period.start <= day <= period.end for period in account.periods)


def known_through(account: Account, day: date) -> date | None:
    """The last day of the unbroken stretch that holds ``day``."""
    return next((p.end for p in account.periods if p.start <= day <= p.end), None)


def knows_all(account: Account, first: date, last: date) -> bool:
    end = known_through(account, first)
    return end is not None and end >= last


def knows_any(account: Account, first: date, last: date) -> bool:
    return any(period.start <= last and period.end >= first for period in account.periods)


def day_state(
    accounts: Sequence[Account], day: date, today: date
) -> tuple[str, list[Missing]]:
    if day > today:
        return LATER, []
    missing = [_missing(account, day) for account in accounts if not knows(account, day)]
    if len(missing) == len(accounts):
        return NONE, missing
    return (SOME if missing else KNOWN), missing


def _missing(account: Account, day: date) -> Missing:
    before = [period for period in account.periods if period.end < day]
    after = [period.start for period in account.periods if period.start > day]
    return Missing(
        account.name,
        before[-1].end if before else None,
        before[-1].basis if before else None,
        after[0] if after else None,
    )
