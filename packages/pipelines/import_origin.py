"""Who or what is importing right now, for the change records."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, replace


@dataclass(frozen=True)
class ImportOrigin:
    actor: str = "system"
    #: No person chose this file: a schedule, a watched folder, a machine login.
    automatic: bool = False
    #: Show a file that overlaps with others before importing it.
    show_overlap_first: bool = False


_ORIGIN: ContextVar[ImportOrigin] = ContextVar("import_origin", default=ImportOrigin())


def current_origin() -> ImportOrigin:
    return _ORIGIN.get()


@contextmanager
def importing_as(origin: ImportOrigin) -> Iterator[None]:
    token = _ORIGIN.set(origin)
    try:
        yield
    finally:
        _ORIGIN.reset(token)


@contextmanager
def importing_automatically(actor: str) -> Iterator[None]:
    """``actor`` is used only if no person started it."""
    origin = current_origin()
    if origin == ImportOrigin():
        origin = ImportOrigin(actor=actor)
    with importing_as(replace(origin, automatic=True, show_overlap_first=False)):
        yield


@contextmanager
def showing_overlap_first(show: bool) -> Iterator[None]:
    with importing_as(replace(current_origin(), show_overlap_first=show)):
        yield
