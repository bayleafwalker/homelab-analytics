"""The calendar: which days are known, and what moved on them."""

from __future__ import annotations

import re
from collections.abc import Callable
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any, Literal
from zoneinfo import ZoneInfo

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from packages.domains.finance.pipelines.almanac_figures import (
    day_view,
    month_view,
    needed_dates,
    shift_month,
)
from packages.pipelines.almanac_reporting import read_calendar
from packages.pipelines.reporting_service import ReportingService
from packages.shared.household_time import local_date
from packages.shared.public_holidays import public_holidays

_MONTH = re.compile(r"[0-9]{4}-(0[1-9]|1[0-2])")
_YEARS = range(1900, 2201)

State = Literal["known", "some", "none", "later"]
Basis = Literal["stated", "rows"]


class Period(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    start: date = Field(alias="from")
    to: date
    basis: Basis = Field(description="rows: known up to the file's last row only.")


class AccountPeriods(BaseModel):
    name: str
    periods: list[Period]


class MissingAccount(BaseModel):
    account: str
    known_to: date | None
    known_to_basis: Basis | None
    known_from: date | None


class Holiday(BaseModel):
    fi: str
    en: str


class DayFigures(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    money_in: Decimal = Field(alias="in")
    out: Decimal
    moves_in: Decimal
    moves_out: Decimal
    moves: int = Field(description="Rows moved between own accounts.")
    rows: int


class DayStatus(BaseModel):
    date: date
    state: State
    missing: list[MissingAccount]
    holiday: Holiday | None


class Day(DayStatus):
    figures: dict[str, DayFigures] = Field(
        description="Per currency; only currencies with rows. Read with the state."
    )


class Totals(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    money_in: Decimal | None = Field(alias="in", description="None: not known.")
    out: Decimal | None
    net: Decimal | None
    moves_in: Decimal | None
    moves_out: Decimal | None
    moves: int | None
    rows: int | None
    accounts_whole: int = Field(description="Accounts known for every day so far.")
    accounts_partly: int
    accounts_total: int
    complete: bool = Field(description="The month is over and every account knows it.")


class MonthTotals(Totals):
    month: str


class Scales(BaseModel):
    day: dict[str, Decimal]
    month: dict[str, Decimal]


class Comparison(BaseModel):
    accounts: list[str]
    all_accounts: bool
    to: date
    previous_to: date
    out: Decimal
    previous_out: Decimal


class AlmanacMonthResponse(BaseModel):
    month: str
    today: date
    accounts: list[AccountPeriods]
    currencies: list[str]
    days: list[Day]
    scales: Scales
    months: dict[str, list[MonthTotals]]
    totals: dict[str, Totals]
    comparison: dict[str, Comparison]


class DayRow(BaseModel):
    payee: str
    account: str
    amount: Decimal
    currency: str
    category: str | None
    own_move: bool


class AlmanacDayResponse(DayStatus):
    today: date
    count: int
    rows: list[DayRow]


class AlmanacUpdatingResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: Literal["calendar_updating"]
    detail: str


_UPDATING = AlmanacUpdatingResponse(
    code="calendar_updating",
    detail="The calendar is updating. Try again in a moment.",
)
_UPDATING_RESPONSES: dict[int | str, dict[str, Any]] = {
    503: {"model": AlmanacUpdatingResponse}
}


def _now() -> datetime:
    return datetime.now(UTC)


def register_almanac_routes(
    app: FastAPI,
    *,
    reporting_service: ReportingService | None,
    household_timezone: ZoneInfo,
    holiday_country: str,
    asked: Callable[[], None],
) -> None:
    def _reporting() -> ReportingService:
        if reporting_service is None:
            raise HTTPException(
                status_code=404,
                detail="The calendar requires a transformation service.",
            )
        return reporting_service

    def _updating(reporting: ReportingService) -> JSONResponse | None:
        """Old figures are not answered as current ones."""
        if not reporting.calendar_lags:
            return None
        return JSONResponse(status_code=503, content=_UPDATING.model_dump())

    @app.get(
        "/reports/almanac/month",
        response_model=AlmanacMonthResponse,
        responses=_UPDATING_RESPONSES,
    )
    async def get_almanac_month(month: str | None = None) -> Any:
        today = local_date(_now(), household_timezone)
        month = month or f"{today:%Y-%m}"
        if not _MONTH.fullmatch(month) or int(month[:4]) not in _YEARS:
            raise HTTPException(status_code=422, detail="Give the month as YYYY-MM.")
        reporting = _reporting()
        if updating := _updating(reporting):
            return updating
        asked()
        first, last = needed_dates(month, today)
        holidays = public_holidays(
            holiday_country, [int(month[:4]), int(shift_month(month, -1)[:4])]
        )
        household, rows = read_calendar(reporting, household_timezone, first, last)
        return month_view(
            household,
            rows,
            month,
            today,
            holidays,
        )

    @app.get(
        "/reports/almanac/day",
        response_model=AlmanacDayResponse,
        responses=_UPDATING_RESPONSES,
    )
    async def get_almanac_day(date: date) -> Any:
        if date.year not in _YEARS:
            raise HTTPException(status_code=422, detail="Give a date as YYYY-MM-DD.")
        reporting = _reporting()
        if updating := _updating(reporting):
            return updating
        asked()
        today = local_date(_now(), household_timezone)
        household, rows = read_calendar(reporting, household_timezone, date, date)
        return day_view(
            household,
            rows,
            date,
            today,
            public_holidays(holiday_country, [date.year]),
        )
