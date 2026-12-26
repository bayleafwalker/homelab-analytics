"""Public holidays of the household's country, from the ``holidays`` package.

The package carries its calendars, so nothing is fetched. The country is set
with ``HOMELAB_ANALYTICS_HOLIDAY_COUNTRY``.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date
from functools import lru_cache

import holidays

HOLIDAY_COUNTRY_ENV = "HOMELAB_ANALYTICS_HOLIDAY_COUNTRY"
DEFAULT_HOLIDAY_COUNTRY = "FI"
_LANGUAGES = {"fi": "fi", "en": "en_US"}
#: Days the package lists that are not public holidays, by (country, its own name).
_NOT_HOLIDAYS = {("FI", "Jouluaatto"), ("FI", "Juhannusaatto")}


def holiday_country(name: str | None) -> str:
    """The country code; raises ValueError for one the package does not have."""
    code = (name or "").strip().upper() or DEFAULT_HOLIDAY_COUNTRY
    if code not in holidays.list_supported_countries():
        raise ValueError(
            f"{HOLIDAY_COUNTRY_ENV} must be a country code such as 'FI', got {code!r}."
        )
    return code


@lru_cache(maxsize=64)
def _year(country: str, year: int) -> dict[date, dict[str, str]]:
    supported = holidays.country_holidays(country).supported_languages
    calendars = {
        # A country without one of the two languages names its days its own way.
        key: holidays.country_holidays(
            country, years=year, language=language if language in supported else None
        )
        for key, language in _LANGUAGES.items()
    }
    return {
        day: {key: str(calendar[day]) for key, calendar in calendars.items()}
        for day in calendars["fi"]
        if (country, str(calendars["fi"][day])) not in _NOT_HOLIDAYS
    }


def public_holidays(country: str, years: Iterable[int]) -> dict[date, dict[str, str]]:
    found: dict[date, dict[str, str]] = {}
    for year in set(years):
        found.update(_year(country, year))
    return found
