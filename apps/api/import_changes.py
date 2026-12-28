"""Taking back an import, bringing it back, and what to show about it."""

from __future__ import annotations

import logging
import threading
import time
from collections import defaultdict
from contextlib import suppress
from datetime import UTC, datetime
from typing import Any
from zoneinfo import ZoneInfo

from fastapi import HTTPException

from apps.api.unfinished_imports import UnfinishedImports
from packages.domains.finance.pipelines.account_transaction_service import (
    ACCOUNT_TRANSACTION_CONTRACT,
    AccountTransactionService,
    UploadRefused,
)
from packages.domains.finance.pipelines.almanac_live import accounts_of_runs
from packages.domains.finance.pipelines.bank_references import read_bank_references
from packages.domains.finance.pipelines.own_numbers import (
    read_own_number_payments,
    read_same_booking_answers,
)
from packages.domains.finance.pipelines.recount import recount_seen, unseen_recounts
from packages.pipelines.account_overlap import (
    NEEDS_ANSWERS,
    UNREADABLE,
    blocked_reason,
    books_accounts,
    overlap_refusal,
    own_file_refusal,
    read_stored_files,
    undecided_files,
)
from packages.pipelines.almanac_reporting import (
    catch_up_almanac,
    published_calendar_is_stale,
)
from packages.pipelines.import_changes import (
    can_be_taken_back,
    preview_import_change,
    settle_import_changes,
    settle_same_bookings,
)
from packages.pipelines.imported_files import (
    file_kind,
    file_outcome,
    is_loaded,
    kept_rows_of,
    on_warehouse,
    read_imported_files,
    uncounted_outcome,
    uncounted_reason,
)
from packages.pipelines.own_number_figures import reopen_stale_figures
from packages.pipelines.reporting_service import ReportingService
from packages.pipelines.reporting_snapshots import run_on_warehouse
from packages.pipelines.run_context import read_run_manifest
from packages.pipelines.runs_in_force import (
    IMPORT,
    find_run_in_force,
    import_state,
    is_in_force,
    taken_back_run_ids,
)
from packages.pipelines.stored_files import OriginalUnreadable
from packages.shared.household_time import local_date
from packages.storage.change_record import ChangeConflict, ChangeRecord, ChangeRequest
from packages.storage.duckdb_store import WarehouseBusyError, WarehouseInUseError
from packages.storage.run_metadata import IngestionRunRecord

logger = logging.getLogger("homelab_analytics.api")

ALREADY_CHANGED = "This was already changed."
NOT_YET = "This kind of import can't be taken back yet."
_RETRY_SECONDS = (2, 5, 15, 60)
_WAIT_SECONDS = 15.0
_HISTORY_LIMIT = 200
_ALL_RUNS = 100_000
#: How often at most being asked for the calendar compares what is published.
_CHECK_SECONDS = 180
#: Files people import; readings and other telemetry are not listed.
_FILE_DATASETS = frozenset(
    {"account_transactions", "subscriptions", "contract_prices", "budgets", "loan_repayments"}
)


def undecided_text(count: int) -> str:
    if not count:
        return ""
    which = "1 booking is" if count == 1 else f"{count} bookings are"
    return (
        f" {which} perhaps in two files and may count twice until you decide: see Review."
    )


class ImportChanges:
    def __init__(
        self,
        *,
        service: AccountTransactionService,
        transformation_service: Any,
        reporting_service: ReportingService | None,
        unfinished_imports: UnfinishedImports,
        household_timezone: ZoneInfo,
    ) -> None:
        self._zone = household_timezone
        self._service = service
        self._runs = service.metadata_repository
        self._transformation = transformation_service
        self._reporting = reporting_service
        # A substitute that only publishes has no calendar to keep current.
        self._calendar = (
            reporting_service if hasattr(reporting_service, "calendar_behind") else None
        )
        self._unfinished = unfinished_imports
        self._stopped = threading.Event()
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()
        self._thread_lock = threading.Lock()
        self._more_to_settle = False
        #: Writing the figures was stopped; the marks can't tell what they show.
        self._publish_again = False
        self._next_check = 0.0
        if self._calendar is not None:
            self._calendar.on_calendar_lag = self._continue_later

    # -- changing ----------------------------------------------------------

    def change(
        self, run_id: str, *, in_force: bool, actor: str, request_id: str, reason: str | None
    ) -> dict[str, Any]:
        """Record the change, then update the figures. Safe to repeat."""
        run = self._changeable(run_id)
        # Locked like an upload, so that no file lands between check and record.
        with self._service.blob_store.lock():
            changes = self._runs.list_changes(IMPORT, run_id)
            newest = changes[-1] if changes else None
            repeated = any(change.request_id == request_id for change in changes)
            # A repeat is fine, unless somebody changed it again in between.
            if repeated != (is_in_force(newest) == in_force):
                raise HTTPException(status_code=409, detail=ALREADY_CHANGED)
            if not repeated:
                if in_force:
                    self._refuse_conflicts(run)
            try:
                self._runs.record_change(
                    ChangeRequest(
                        target_kind=IMPORT,
                        target_id=run_id,
                        value={"in_force": in_force},
                        actor=actor,
                        request_id=request_id,
                        prior_seq=newest.seq if newest else 0,
                        reason=reason,
                    )
                )
            except (ChangeConflict, ValueError) as exc:
                raise HTTPException(status_code=409, detail=ALREADY_CHANGED) from exc
        updated = self._settle_or_continue_later()
        if in_force and updated:
            # Taken back before its rows were loaded: they are loaded now.
            self._unfinished.finish(run)
        undecided = self.undecided()
        return {
            "run": {**self.describe(run), "run_id": run_id, "file_name": run.file_name},
            "message": ("Brought back." if in_force else "Taken back.")
            + ("" if updated else " The figures will follow in a moment.")
            + undecided_text(undecided),
            "figures_updated": updated,
            "undecided": undecided,
        }

    def undecided(self) -> int:
        """Bookings that may be in two files, and both count until somebody says."""
        return sum(count for _, count in undecided_files(self._runs, self._service.blob_store))

    def preview(self, run_id: str, *, in_force: bool) -> dict[str, Any]:
        """What the change would do, by doing it and undoing it."""
        run = self._changeable(run_id)
        if is_in_force(self._newest(run_id)) == in_force:
            raise HTTPException(status_code=409, detail=ALREADY_CHANGED)
        if in_force:
            self._refuse_conflicts(run)
        self.settle()
        return {
            "file_name": run.file_name,
            **preview_import_change(
                self._transformation,
                self._runs,
                run_id,
                in_force=in_force,
                zone=self._zone,
                today=local_date(datetime.now(UTC), self._zone),
            ),
        }

    def _changeable(self, run_id: str) -> IngestionRunRecord:
        run = self._runs.get_run(run_id)
        if self._transformation is None or not can_be_taken_back(run):
            raise HTTPException(status_code=409, detail=NOT_YET)
        return run

    def _refuse_conflicts(self, run: IngestionRunRecord) -> None:
        """The checks a new upload of the same file would meet."""
        same = find_run_in_force(self._runs, run.sha256, run.dataset_name)
        if same is not None:
            raise UploadRefused(
                f"{run.file_name} can't be brought back: the same file is imported as "
                f"{same.file_name}, on {same.created_at.day} {same.created_at:%b %Y}. "
                "Take that one back first.",
                same.run_id,
            )
        if not books_accounts(run.header):
            reason = self._uncounted(run)
            if reason is not None:
                raise UploadRefused(
                    f"{run.file_name} can't be brought back: none of its rows can count. {reason}"
                )
            if self.file_unreadable(run):
                raise self._unreadable(run)
            return  # Only account bookings can count twice.
        try:
            self._refuse_overlap(run)
        except UploadRefused as exc:
            if exc.blocked_by_run_id is None or exc.reason is not None:
                raise
            other = self._runs.get_run(exc.blocked_by_run_id)
            raise UploadRefused(
                f"{run.file_name} can't be brought back: {other.file_name} counts for the same "
                "account and dates, so bookings would count twice. Take that one back first.",
                other.run_id,
            ) from exc

    def _unreadable(
        self, run: IngestionRunRecord, cause: Exception | None = None
    ) -> UploadRefused:
        return UploadRefused(
            own_file_refusal(run, "it can't be brought back", cause), reason=UNREADABLE
        )

    def _refuse_overlap(self, run: IngestionRunRecord) -> None:
        try:
            stored = read_stored_files(run, self._service.blob_store)
            if stored.source is None:
                raise OriginalUnreadable(run.run_id)
        except Exception as exc:  # Every store raises its own type.
            logger.warning("import cannot be brought back", exc_info=True)
            raise self._unreadable(run, exc) from exc
        source, canonical = stored.source, stored.canonical
        if stored.converted and run.dataset_name == ACCOUNT_TRANSACTION_CONTRACT.dataset_name:
            self._service.refuse_conflicting_bookings(canonical)
        refusal = overlap_refusal(
            source, canonical, list(run.header), self._runs, self._service.blob_store
        )
        if refusal is not None:
            raise UploadRefused(refusal.message, refusal.run_id, refusal.reason)

    # -- figures -----------------------------------------------------------

    def settle(self) -> bool:
        if self._transformation is None:
            return False
        # Not longer: this may run on the event loop, where health checks wait too.
        if not self._lock.acquire(timeout=_WAIT_SECONDS):
            raise WarehouseInUseError(_WAIT_SECONDS)
        try:
            # An import taken back before its references were read needs them now.
            read_bank_references(self._service, self._transformation)
            read_own_number_payments(self._service, self._transformation)
            read_same_booking_answers(self._runs, self._transformation)
            # Likewise the rows of files that an earlier release loaded.
            read_imported_files(self._runs, self._service.blob_store, self._transformation)
            reopen_stale_figures(self._transformation, self._runs)
            again, self._publish_again = self._publish_again, True
            updated = settle_import_changes(
                self._transformation, self._reporting, self._runs, publish_again=again
            )
            settle_same_bookings(self._transformation, self._reporting, self._runs)
            self._publish_again = False
            self._catch_up_calendar()
            return updated
        finally:
            self._lock.release()

    def _catch_up_calendar(self) -> None:
        if self._calendar is not None and self._calendar.calendar_lags:
            catch_up_almanac(self._transformation, self._calendar)

    def check_calendar_soon(self) -> None:
        """For when the calendar is asked for: looks on the side, and not every time.

        A worker can change the warehouse and fail to publish; only this sees it.
        """
        if self._calendar is None or self._transformation is None:
            return
        with self._thread_lock:
            if time.monotonic() < self._next_check:
                return
            self._next_check = time.monotonic() + _CHECK_SECONDS
        threading.Thread(target=self._check_calendar, name="calendar-check", daemon=True).start()

    def _check_calendar(self) -> None:
        calendar = self._calendar
        if calendar is None or calendar.calendar_lags:
            return
        try:
            if published_calendar_is_stale(self._transformation, calendar):
                calendar.calendar_behind()
        except Exception:
            logger.warning("calendar not compared", exc_info=True)

    def follow(self) -> bool:
        """Bring the figures up to a change that was just recorded."""
        return self._settle_or_continue_later()

    def finish(self, run: IngestionRunRecord) -> bool:
        """Load an import that was stopped on its way to the figures, now or soon."""
        try:
            self._unfinished.finish(run)
            return True
        except Exception:
            logger.warning("import not finished yet; trying again", exc_info=True)
            self._continue_later()
            return False

    def _finish_answered(self) -> None:
        """Files that a person answered for, and that were stopped after that.

        Any other saved upload is finished by its own page: whoever sent it sees
        that it did not arrive.
        """
        runs = self._runs.list_runs(limit=_ALL_RUNS)
        held = {
            (run.dataset_name, run.sha256) for run in runs if blocked_reason(run) == NEEDS_ANSWERS
        }
        answered = [run for run in runs if (run.dataset_name, run.sha256) in held]
        waiting = self._unfinished.awaiting(answered)
        for run in answered:
            if run.run_id in waiting:
                self._unfinished.finish(run)

    def _settle_or_continue_later(self) -> bool:
        try:
            self.settle()
            return True
        except Exception:
            # Recorded already, so the figures only need to catch up.
            logger.warning("figures not updated yet; trying again", exc_info=True)
            self._continue_later()
            return False

    def _continue_later(self) -> None:
        with self._thread_lock:
            # A retry that is running may have read the changes before this one.
            self._more_to_settle = True
            if self._thread is None:
                thread = threading.Thread(
                    target=self._catch_up, name="import-changes", daemon=True
                )
                thread.start()
                self._thread = thread

    def _catch_up(self) -> None:
        attempt = 0
        while not self._stopped.wait(_RETRY_SECONDS[min(attempt, len(_RETRY_SECONDS) - 1)]):
            attempt += 1
            with self._thread_lock:
                self._more_to_settle = False
            try:
                self.settle()
                self._finish_answered()
            except Exception:
                logger.warning("figures not updated yet; trying again", exc_info=True)
                continue
            with self._thread_lock:
                if not self._more_to_settle:
                    self._thread = None
                    return
        with self._thread_lock:
            self._thread = None

    def start(self) -> None:
        """Finish what an earlier process was stopped in; never fails."""
        self._stopped.clear()
        if self._transformation is None:
            return
        if self._calendar is not None:
            # Until looked at: an upgrade or an older release may have left it behind.
            self._calendar.calendar_behind(retry=False)
        if import_state(self._runs).seq:
            if self._settle_or_continue_later():
                self._finish_or_continue_later()
            return
        try:
            with self._lock:
                settle_same_bookings(self._transformation, self._reporting, self._runs)
                self._catch_up_calendar()
        except Exception:
            logger.warning("calendar not current yet; trying again", exc_info=True)
            self._continue_later()
        else:
            self._finish_or_continue_later()

    def _finish_or_continue_later(self) -> None:
        try:
            self._finish_answered()
        except Exception:
            logger.warning("import not finished yet; trying again", exc_info=True)
            self._continue_later()

    def stop(self) -> None:
        self._stopped.set()
        with self._thread_lock:
            thread = self._thread
        if thread is not None:
            # Stopped halfway it could leave older figures over newer ones.
            thread.join(_WAIT_SECONDS)

    # -- what an update changed --------------------------------------------

    def recounts(self) -> list[dict[str, Any]]:
        if self._transformation is None:
            return []
        found = on_warehouse(
            self._transformation,
            "recount.unseen",
            lambda service: unseen_recounts(service.store),
            write=False,
        )

        def files(run_ids: list[str]) -> list[dict[str, str]]:
            named = []
            for run_id in run_ids:
                with suppress(KeyError):
                    named.append(
                        {"run_id": run_id, "file_name": self._runs.get_run(run_id).file_name}
                    )
            return named

        for recount in found:
            for booking in recount["bookings"]:
                booking["files"] = files(booking.pop("run_ids"))
        return found

    def recount_seen(self, recount_id: str, actor: str) -> None:
        found = self._transformation is not None and on_warehouse(
            self._transformation,
            "recount.seen",
            lambda service: recount_seen(service.store, recount_id, actor),
            write=True,
        )
        if not found:
            raise HTTPException(status_code=404, detail="There is no such note.")

    # -- showing -----------------------------------------------------------

    def _newest(self, run_id: str) -> ChangeRecord | None:
        changes = self._runs.list_changes(IMPORT, run_id)
        return changes[-1] if changes else None

    def describe(self, run: IngestionRunRecord) -> dict[str, Any]:
        changes = self._runs.list_changes(IMPORT, run.run_id)
        return _describe(run, changes)

    def file_unreadable(self, run: IngestionRunRecord) -> bool:
        """Whether the stored file is missing or damaged: it can't be brought back then."""
        if not can_be_taken_back(run):
            return False
        if not books_accounts(run.header):
            # The warehouse keeps the rows of these files once they are loaded.
            return (
                self._needs_file(run)
                and self._uncounted(run) is None
                and not self._kept_file_readable(run)
            )
        try:
            return read_stored_files(run, self._service.blob_store).source is None
        except Exception:  # Every store raises its own type.
            return True

    def blocked_by(self, run: IngestionRunRecord) -> str | None:
        """The import in the way of a refused one, to offer taking it back."""
        if run.passed:
            return None
        try:
            found = read_run_manifest(self._service.blob_store, run.manifest_path).get(
                "blocked_by_run_id"
            )
        except (KeyError, OSError, ValueError):
            return None
        return str(found) if found else None

    def _needs_file(self, run: IngestionRunRecord) -> bool:
        """Whether a file of another kind than accounts was never loaded."""
        if self._transformation is None or file_kind(run.header) is None:
            return False
        try:
            return run_on_warehouse(
                self._transformation,
                "imported_files.needs_file",
                lambda store: not is_loaded(store, run.run_id),
                write=False,
            )
        except WarehouseBusyError:
            return False

    def _kept_file_readable(self, run: IngestionRunRecord) -> bool:
        try:
            kept_rows_of(self._service.blob_store, run)
        except Exception:  # Whatever a store or a damaged file raises.
            return False
        return True

    def _uncounted(self, run: IngestionRunRecord) -> str | None:
        if self._transformation is None or file_kind(run.header) is None:
            return None
        try:
            return run_on_warehouse(
                self._transformation,
                "imported_files.uncounted",
                lambda store: uncounted_reason(store, self._service.blob_store, run),
                write=False,
            )
        except WarehouseBusyError:
            return None

    def outcome(self, run: IngestionRunRecord) -> dict[str, Any] | None:
        if self._transformation is None or file_kind(run.header) is None:
            return None
        reason = self._uncounted(run)
        if reason is not None:
            return uncounted_outcome(reason)
        try:
            return run_on_warehouse(
                self._transformation,
                "imported_files.outcome",
                lambda store: file_outcome(
                    store,
                    run.run_id,
                    taken_back_run_ids(self._runs),
                    lambda other: self._runs.get_run(other).file_name,
                ),
                write=False,
            )
        except (KeyError, WarehouseBusyError):
            return None  # The page is worth showing without it.

    def _accounts_of_runs(self) -> dict[str, list[str]]:
        if self._transformation is None:
            return {}
        try:
            return run_on_warehouse(
                self._transformation,
                "almanac.accounts_of_runs",
                accounts_of_runs,
                write=False,
            )
        except WarehouseBusyError:
            return {}  # History is worth showing without them.

    def history(self) -> dict[str, Any]:
        """What was done with files, newest first, and how many lines there are."""
        changes: dict[str, list[ChangeRecord]] = defaultdict(list)
        for change in self._runs.list_changes(IMPORT):
            changes[change.target_id].append(change)
        accounts = self._accounts_of_runs()
        entries = []
        for run in self._runs.list_runs():
            if not run.passed or not (
                run.run_id in changes
                or run.dataset_name in _FILE_DATASETS
                or can_be_taken_back(run)
            ):
                continue
            described = _describe(run, changes[run.run_id])
            shown = described["changes"]
            if not shown or shown[0]["action"] != "imported":
                shown = [
                    {
                        "seq": None,
                        "action": "imported",
                        "actor": None,
                        "at": run.created_at.isoformat(),
                        "reason": None,
                    },
                    *shown,
                ]
            reason = self._uncounted(run)
            for number, change in enumerate(shown):
                entries.append(
                    {
                        **change,
                        "run_id": run.run_id,
                        "note": uncounted_outcome(reason)["messages"][0] if reason else None,
                        "file_name": run.file_name,
                        "accounts": accounts.get(run.run_id, []),
                        "dataset_name": run.dataset_name,
                        # Only the newest line of an import offers a change.
                        "can_take_back": number == len(shown) - 1 and described["can_take_back"],
                        "can_bring_back": number == len(shown) - 1 and described["can_bring_back"],
                    }
                )
        entries.sort(key=lambda entry: (entry["at"], entry["seq"] or 0), reverse=True)
        return {"entries": entries[:_HISTORY_LIMIT], "total": len(entries)}


def _describe(run: IngestionRunRecord, changes: list[ChangeRecord]) -> dict[str, Any]:
    taken_back = not is_in_force(changes[-1] if changes else None)
    changeable = can_be_taken_back(run)
    return {
        "taken_back": taken_back,
        "can_take_back": changeable and not taken_back,
        "can_bring_back": changeable and taken_back,
        "changes": [
            {
                "seq": change.seq,
                "action": _action(change),
                "actor": change.actor,
                "at": change.recorded_at.isoformat(),
                "reason": change.reason,
            }
            for change in changes
        ],
    }


def _action(change: ChangeRecord) -> str:
    if not is_in_force(change):
        return "taken_back"
    return "brought_back" if change.prior_seq else "imported"
