"""Make the figures follow what was taken back or brought back.

The change record is written first. ``settle_import_changes`` then brings the
warehouse and the published tables up to it, and notes how far each has come.
It repeats safely, so whatever stopped it, calling it again finishes the work.
"""

from __future__ import annotations

from contextlib import suppress
from datetime import date
from typing import Any, cast
from zoneinfo import ZoneInfo

from packages.domains.finance.pipelines.almanac_coverage import knows_all
from packages.domains.finance.pipelines.almanac_figures import (
    Household,
    has_figures,
    month_bounds,
    months_shown,
)
from packages.domains.finance.pipelines.almanac_live import live_coverage, live_day_sums
from packages.domains.finance.pipelines.own_numbers import answered_since, figures_seq
from packages.domains.finance.pipelines.recount import recount, recount_once
from packages.domains.finance.pipelines.same_bookings import plan_rekeying
from packages.domains.finance.pipelines.scenario_service import get_latest_transaction_run_id
from packages.domains.finance.pipelines.subscription_models import (
    MART_SUBSCRIPTION_SUMMARY_TABLE,
)
from packages.domains.finance.pipelines.transaction_models import (
    FACT_TRANSACTION_CURRENT_TABLE,
    INGEST_BATCH_TABLE,
    TRANSACTION_OBSERVATION_TABLE,
)
from packages.domains.finance.pipelines.transaction_recompute import (
    read_import_mark,
    read_taken_back,
    recompute_transactions,
    write_import_mark,
)
from packages.pipelines.account_overlap import books_accounts
from packages.pipelines.almanac_reporting import household_of
from packages.pipelines.household_packages import (
    BUILTIN_TRANSFORMATION_PACKAGE_SPECS,
    get_builtin_transformation_package_spec,
)
from packages.pipelines.imported_files import (
    FILE_KINDS,
    count_imported_files,
    facts_in_force,
    file_kind,
    keys_of,
    loaded_kinds,
    on_warehouse,
    rebuild_imported_files,
)
from packages.pipelines.reporting_service import ReportingService, publish_account_figures
from packages.pipelines.reporting_snapshots import show_snapshots_in_force
from packages.pipelines.runs_in_force import (
    IMPORT,
    ChangeReader,
    ImportState,
    import_state,
    is_in_force,
)
from packages.pipelines.transformation_service import TransformationService
from packages.storage.run_metadata import IngestionRunRecord

_WAREHOUSE = "warehouse"
_PUBLISHED = "published"
#: 1 from when pairs were worked in until the figures are published.
_PAIRS_UNPUBLISHED = "same_bookings_unpublished"
_ACCOUNT_PACKAGE = next(
    spec
    for spec in BUILTIN_TRANSFORMATION_PACKAGE_SPECS
    if spec.handler_key == "account_transactions"
)


#: Refreshed after every other mart they are composed from.
_OVERVIEW_MARTS = (
    "mart_household_overview",
    "mart_open_attention_items",
    "mart_recent_significant_changes",
    "mart_current_operating_baseline",
    "mart_household_cost_model",
    "mart_cost_trend_12m",
    "mart_affordability_ratios",
    "mart_recurring_cost_baseline",
)


def can_be_taken_back(run: IngestionRunRecord) -> bool:
    """Account and kept-file imports, whichever route they came by."""
    return run.passed and (books_accounts(run.header) or file_kind(run.header) is not None)


def _touched(metadata_repository: Any, since: int) -> list[IngestionRunRecord]:
    """The runs taken back or brought back after ``since``."""
    changed = dict.fromkeys(
        record.target_id
        for record in metadata_repository.list_changes(IMPORT)
        # The record an import starts with changes nothing.
        if record.seq > since and (record.prior_seq or not is_in_force(record))
    )
    runs = []
    for run_id in changed:
        with suppress(KeyError):
            runs.append(metadata_repository.get_run(run_id))
    return runs


def _kinds(runs: list[IngestionRunRecord]) -> list[str]:
    return [kind.name for run in runs if (kind := file_kind(run.header)) is not None]


def _computed_from(
    runs: list[IngestionRunRecord], answered: bool
) -> tuple[list[str], list[str]]:
    """(publications, marts) that imports of these runs' kinds, or an answer, change."""
    accounts = answered or any(books_accounts(run.header) for run in runs)
    return _computed_for(accounts, _kinds(runs))


def _computed_for(accounts: bool, kinds: list[str]) -> tuple[list[str], list[str]]:
    specs = [_ACCOUNT_PACKAGE] if accounts else []
    specs += [
        get_builtin_transformation_package_spec(FILE_KINDS[name].package_id)
        for name in dict.fromkeys(kinds)
    ]
    publications = dict.fromkeys(key for spec in specs for key in spec.publication_keys)
    marts = dict.fromkeys(key for spec in specs for key in spec.refresh_publication_keys)
    ordered = [key for key in marts if key not in _OVERVIEW_MARTS]
    ordered += [key for key in _OVERVIEW_MARTS if key in marts]
    return list(publications), ordered


def _version(service: TransformationService) -> tuple[int, int, int]:
    batches = service.store.fetchall(f"SELECT count(*) FROM {INGEST_BATCH_TABLE}")
    return (
        read_import_mark(service.store, _WAREHOUSE),
        read_import_mark(service.store, _PUBLISHED),
        int(batches[0][0]) + count_imported_files(service.store),
    )


def figures_version(transformation_service: Any) -> tuple[int, int, int]:
    """Differs whenever an import was loaded, taken back or brought back."""
    return on_warehouse(transformation_service, "import_changes.read", _version, write=False)


def after_account_publish(
    reporting_service: ReportingService, started_at: tuple[int, int, int]
) -> None:
    """Catch up with what arrived while an import was being published.

    Another import may have finished between reading rows here and writing
    them, so every table an import can change is written again.
    """
    service = reporting_service.transformation_service
    repository = on_warehouse(
        service, "import_changes.runs", lambda owner: owner.run_metadata_store, write=False
    )
    if repository is None:
        return
    settle_import_changes(service, reporting_service, repository)
    for _ in range(5):
        now = figures_version(service)
        if now == started_at:
            return
        _publish(service, reporting_service, repository, since=None)
        started_at = now
    # Still changing: whoever changes them last publishes them too.


def apply_import_changes(
    service: TransformationService, state: ImportState, metadata_repository: ChangeReader
) -> None:
    """Recompute rows and marts, as one transaction with the note that it is done."""
    with service.store.atomic():
        recount_once(service.store)
        since = read_import_mark(service.store, _WAREHOUSE)
        upto = figures_seq(service.store, metadata_repository, state.seq)
        touched = _touched(metadata_repository, since)
        recompute_transactions(
            service.store, read_taken_back(service.store) ^ state.taken_back, state.taken_back
        )
        rebuild_imported_files(service.store, _kinds(touched), state.taken_back)
        answered = answered_since(metadata_repository, since)
        service.refresh_publications(_computed_from(touched, answered)[1])
        write_import_mark(service.store, _WAREHOUSE, upto)


def settle_import_changes(
    transformation_service: Any,
    reporting_service: ReportingService | None,
    metadata_repository: ChangeReader,
    *,
    publish_again: bool = False,
) -> bool:
    """Bring all figures up to the change records; True if there was work.

    ``publish_again``: also when the marks say that all is done, because writing
    the figures was stopped before it was known that nothing newer was lost.
    """

    def apply(service: TransformationService) -> None:
        with service.store.atomic():
            # Read again while holding the lock: an older state must not win.
            state = import_state(metadata_repository)
            if read_import_mark(service.store, _WAREHOUSE) < state.seq:
                apply_import_changes(service, state, metadata_repository)

    target = import_state(metadata_repository).seq
    applied, published, _ = figures_version(transformation_service)
    if min(applied, published) >= target and not publish_again:
        return False
    if applied < target:
        on_warehouse(transformation_service, "import_changes.apply", apply, write=True)
    shown = _publish_until_still(
        transformation_service,
        reporting_service,
        metadata_repository,
        since=None if publish_again else published,
    )

    def finish(service: TransformationService) -> None:
        if read_import_mark(service.store, _PUBLISHED) < shown:
            write_import_mark(service.store, _PUBLISHED, shown)

    on_warehouse(transformation_service, "import_changes.published", finish, write=True)
    return True


def _publish_until_still(
    transformation_service: Any,
    reporting_service: ReportingService | None,
    metadata_repository: ChangeReader,
    *,
    since: int | None,
) -> int:
    """Publish; returns the newest change that the figures now show.

    Another process may load or change something between reading rows here and
    writing them to the published store; the last one to write looks again.
    """
    for _ in range(5):
        before = figures_version(transformation_service)
        _publish(transformation_service, reporting_service, metadata_repository, since=since)
        if figures_version(transformation_service) == before:
            return before[0]
    raise RuntimeError("the figures kept changing while they were published")


def _publish(
    transformation_service: Any,
    reporting_service: ReportingService | None,
    metadata_repository: ChangeReader,
    *,
    since: int | None,
) -> None:
    """Publish what changes after ``since`` touched; everything if None."""
    if reporting_service is None:
        return
    latest = on_warehouse(
        transformation_service,
        "import_changes.latest",
        lambda service: get_latest_transaction_run_id(service.store),
        write=False,
    )
    if since is None:
        kinds = on_warehouse(
            transformation_service,
            "import_changes.kinds",
            lambda service: loaded_kinds(service.store),
            write=False,
        )
        publications, marts = _computed_for(True, kinds)
    else:
        publications, marts = _computed_from(
            _touched(metadata_repository, since), answered_since(metadata_repository, since)
        )
    publish_account_figures(
        reporting_service,
        publications=publications,
        marts=marts,
        run_id=latest,
    )
    show_snapshots_in_force(
        transformation_service,
        reporting_service.publication_store,
        retention_months=reporting_service.snapshot_retention_months,
        emptied=_emptied_snapshots(transformation_service),
    )


def _emptied_snapshots(transformation_service: Any) -> list[str]:
    """An install that never had a subscription has no snapshot of them."""
    found = on_warehouse(
        transformation_service,
        "import_changes.subscriptions",
        lambda service: service.store.fetchall(
            f"SELECT count(*) FROM {MART_SUBSCRIPTION_SUMMARY_TABLE}"
        ),
        write=False,
    )
    return [] if found[0][0] else [MART_SUBSCRIPTION_SUMMARY_TABLE]


def settle_same_bookings(
    transformation_service: Any,
    reporting_service: ReportingService | None,
    metadata_repository: ChangeReader,
) -> None:
    """Bring the figures up to pairs that no change record tells of.

    Those of files loaded by an earlier release, or whose references could not
    be read until now. What changes is kept as a note for a person to see.
    """

    def behind(service: TransformationService) -> bool:
        return bool(
            read_import_mark(service.store, _PAIRS_UNPUBLISHED)
            or plan_rekeying(service.store).changed
        )

    def apply(service: TransformationService) -> None:
        with service.store.atomic():
            if recount(service.store):
                service.refresh_publications(_computed_for(True, [])[1])
                write_import_mark(service.store, _PAIRS_UNPUBLISHED, 1)

    def finish(service: TransformationService) -> None:
        write_import_mark(service.store, _PAIRS_UNPUBLISHED, 0)

    if not on_warehouse(transformation_service, "same_bookings.compare", behind, write=False):
        return
    on_warehouse(transformation_service, "same_bookings.apply", apply, write=True)
    _publish_until_still(
        transformation_service, reporting_service, metadata_repository, since=None
    )
    on_warehouse(transformation_service, "same_bookings.published", finish, write=True)


class _Undo(Exception):
    pass


def preview_import_change(
    transformation_service: Any,
    metadata_repository: ChangeReader,
    run_id: str,
    *,
    in_force: bool,
    zone: ZoneInfo,
    today: date,
) -> dict[str, Any]:
    """Make the change in a transaction, read the result, and roll it back."""
    run = cast(Any, metadata_repository).get_run(run_id)
    if not books_accounts(run.header):
        return _preview_kept_file(
            transformation_service, metadata_repository, run, in_force=in_force
        )

    def measure(service: TransformationService) -> dict[str, Any]:
        store = service.store
        result: dict[str, Any] = {}

        def counted() -> set[str]:
            found = store.fetchall(f"SELECT entity_key FROM {FACT_TRANSACTION_CURRENT_TABLE}")
            return {str(row[0]) for row in found}

        def keys() -> dict[str, tuple[str, str | None]]:
            """Of every row: which transaction it is, and its file."""
            found = store.fetchall(
                f"SELECT observation_id, entity_key, run_id FROM {TRANSACTION_OBSERVATION_TABLE} "
                f"JOIN {INGEST_BATCH_TABLE} USING (batch_id) WHERE entity_key IS NOT NULL"
            )
            return {str(row[0]): (str(row[1]), row[2]) for row in found}

        def calendar() -> tuple[Household, dict[tuple[date, str], tuple[Any, Any]]]:
            return household_of(live_coverage(store), zone), live_day_sums(store)

        with suppress(_Undo), store.atomic():
            taken_back = import_state(metadata_repository).taken_back
            after_change = taken_back - {run_id} if in_force else taken_back | {run_id}
            state_before = (keys(), counted())
            calendar_before = calendar()
            recompute_transactions(store, {run_id}, after_change)
            state_after = (keys(), counted())
            with_file, without = (
                (state_after, state_before) if in_force else (state_before, state_after)
            )
            rows, kept = _rows_of(run_id, with_file, without)
            nothing = (0, 0)
            (before, days_before), (after, days_after) = calendar_before, calendar()
            names = before.names | after.names
            result = {
                "accounts_gone": sorted(names[key] for key in before.names.keys() - after.names),
                "accounts_added": sorted(names[key] for key in after.names.keys() - before.names),
                "days": [
                    {
                        "date": day.isoformat(),
                        "currency": currency,
                        "in_before": str(days_before.get((day, currency), nothing)[0]),
                        "in_after": str(days_after.get((day, currency), nothing)[0]),
                        "out_before": str(days_before.get((day, currency), nothing)[1]),
                        "out_after": str(days_after.get((day, currency), nothing)[1]),
                    }
                    for day, currency in sorted(days_before.keys() | days_after.keys())
                    if days_before.get((day, currency), nothing)
                    != days_after.get((day, currency), nothing)
                ],
                "rows_changed": rows - kept,
                "rows_unchanged": kept,
                "months": _changed_months(before, days_before, after, days_after, today),
            }
            raise _Undo
        return result

    return on_warehouse(transformation_service, "import_changes.preview", measure, write=True)


_Rows = tuple[dict[str, tuple[str, str | None]], set[str]]


def _rows_of(run_id: str, with_file: _Rows, without: _Rows) -> tuple[int, int]:
    """How many bookings the file has, and how many of them count without it.

    A booking that another file has too can go by another key there.
    """
    keys, counted = with_file
    own = {key for key, run in keys.values() if run == run_id} & counted
    still = {key for row, (key, _) in keys.items() if without[0][row][0] in without[1]}
    return len(own), len(own & still)


_DaySums = dict[tuple[date, str], tuple[Any, Any]]


def _changed_months(
    before: Household,
    days_before: _DaySums,
    after: Household,
    days_after: _DaySums,
    today: date,
) -> list[dict[str, Any]]:
    """Each month whose sums, or whether it has any, the change alters."""

    def sums(days: _DaySums) -> dict[tuple[str, str], tuple[Any, Any]]:
        months: dict[tuple[str, str], tuple[Any, Any]] = {}
        for (day, currency), (money_in, money_out) in days.items():
            key = (f"{day:%Y-%m}", currency)
            total_in, total_out = months.get(key, (0, 0))
            months[key] = (total_in + money_in, total_out + money_out)
        return months

    def shown(
        household: Household, months: dict[tuple[str, str], tuple[Any, Any]], key: tuple[str, str]
    ) -> tuple[bool, Any, Any]:
        month, currency = key
        known = has_figures(household, month, today, currency, booked=key in months)
        return (known, *months.get(key, (0, 0)))

    def missing(household: Household, month: str) -> list[str]:
        first, last = month_bounds(month)
        until = max(first, min(last, today))
        return [a.name for a in household.accounts if not knows_all(a, first, until)]

    old, new = sums(days_before), sums(days_after)
    changed = []
    for key in sorted(old.keys() | new.keys() | months_shown(before) | months_shown(after)):
        known_before, income_before, expense_before = shown(before, old, key)
        known_after, income_after, expense_after = shown(after, new, key)
        if (known_before, income_before, expense_before) == (
            known_after,
            income_after,
            expense_after,
        ):
            continue
        changed.append(
            {
                "month": key[0],
                "currency": key[1],
                "income_before": str(income_before),
                "income_after": str(income_after),
                "expense_before": str(expense_before),
                "expense_after": str(expense_after),
                "known_before": known_before,
                "known_after": known_after,
                "missing_before": missing(before, key[0]),
                "missing_after": missing(after, key[0]),
            }
        )
    return changed


#: The mart and the sum a person would look at first, for each kind.
_HEADLINES: dict[str, tuple[str, str, str]] = {
    "budgets": (
        "mart_budget_variance",
        "Budget for {month}",
        "SELECT period_label, currency, sum(target_amount) FROM mart_budget_variance "
        "GROUP BY period_label, currency",
    ),
    "subscriptions": (
        "mart_subscription_summary",
        "Subscriptions per month",
        "SELECT '', currency, sum(monthly_equivalent) FROM mart_subscription_summary "
        "WHERE status = 'active' GROUP BY currency",
    ),
    "contract_prices": (
        "mart_contract_price_current",
        "{month}",
        # A price has more decimals than money, so it is written out here.
        "SELECT contract_name || ', ' || price_component || ' from ' || valid_from, '', "
        "string_agg(rtrim(rtrim(unit_price::VARCHAR, '0'), '.') || ' ' || currency, ', ' "
        "ORDER BY unit_price) FROM mart_contract_price_current GROUP BY ALL",
    ),
    "loan_repayments": (
        "mart_debt_overview",
        "Left to pay on loans",
        "SELECT '', currency, sum(outstanding_balance) FROM mart_debt_overview "
        "WHERE debt_type <> 'account_credit' GROUP BY currency",
    ),
}


def _preview_kept_file(
    transformation_service: Any,
    metadata_repository: ChangeReader,
    run: IngestionRunRecord,
    *,
    in_force: bool,
) -> dict[str, Any]:
    kind = file_kind(run.header)
    assert kind is not None
    mart, label, query = _HEADLINES[kind.name]

    def measure(service: TransformationService) -> dict[str, Any]:
        store = service.store
        result: dict[str, Any] = {}

        def rows(taken_back: frozenset[str]) -> dict[str, dict[str, Any]]:
            return {
                key: {name: str(value) for name, value in fact.items() if name != "run_id"}
                for key, (fact, _) in facts_in_force(store, kind, taken_back).items()
            }

        with suppress(_Undo), store.atomic():
            taken_back = import_state(metadata_repository).taken_back
            after_change = taken_back - {run.run_id} if in_force else taken_back | {run.run_id}
            rows_before = rows(taken_back)

            def headline() -> dict[tuple[str, str], str]:
                service.publication_refresh_registry.refresh(service, (mart,))
                return {
                    (str(month), str(currency)): _amount(value)
                    for month, currency, value in store.fetchall(query)
                }

            before = headline()
            missing = "none" if kind.name == "contract_prices" else "0"
            own = keys_of(store, kind, run.run_id)
            rebuild_imported_files(store, {kind.name}, after_change)
            rows_after, after = rows(after_change), headline()
            gone = len(own & (rows_before.keys() - rows_after.keys()))
            added = len(own & (rows_after.keys() - rows_before.keys()))
            kept = own & rows_before.keys() & rows_after.keys()
            replaced = sum(_differs(rows_before[key], rows_after[key]) for key in kept)
            result = {
                "rows_changed": added if in_force else gone,
                "rows_replaced": replaced,
                "rows_unchanged": len(kept) - replaced,
                "months": [],
                "headline": [
                    {
                        "label": label.format(month=line[0]),
                        "currency": line[1],
                        "before": before.get(line, missing),
                        "after": after.get(line, missing),
                    }
                    for line in sorted(before.keys() | after.keys())
                    if before.get(line) != after.get(line)
                ],
            }
            raise _Undo
        return result

    return on_warehouse(transformation_service, "import_changes.preview", measure, write=True)


def _amount(value: Any) -> str:
    return str(value) if isinstance(value, str) else f"{value:.2f}"


def _differs(one: dict[str, str], two: dict[str, str]) -> bool:
    def plain(value: str) -> str:
        return value.rstrip("0").rstrip(".") if "." in value else value

    return any(plain(one[name]) != plain(two.get(name, "")) for name in one)
