from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Literal, Union, cast

from pydantic import BaseModel, ConfigDict, Field, create_model

from packages.platform.publication_contracts import (
    PublicationColumnContract,
    PublicationContract,
    UiDescriptorContract,
)
from packages.platform.publication_index import PublicationSemanticIndexEntry


class PublicationColumnContractModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    storage_type: str
    json_type: str
    nullable: bool
    description: str
    semantic_role: str
    unit: str | None = None
    grain: str | None = None
    aggregation: str | None = None
    filterable: bool
    sortable: bool


class PublicationContractModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    publication_key: str
    relation_name: str
    schema_name: str
    schema_version: str
    display_name: str
    description: str | None = None
    pack_name: str | None = None
    pack_version: str | None = None
    visibility: str
    retention_policy: str
    lineage_required: bool
    supported_renderers: list[str]
    renderer_hints: dict[str, str]
    ui_descriptor_keys: list[str]
    columns: list[PublicationColumnContractModel]
    freshness_state: str | None = None
    completeness_pct: int | None = None
    confidence_verdict: str | None = None
    assessed_at: str | None = None


class UiDescriptorContractModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: str
    nav_label: str
    nav_path: str
    kind: str
    publication_keys: list[str]
    icon: str | None = None
    required_permissions: list[str]
    supported_renderers: list[str]
    renderer_hints: dict[str, str]
    default_filters: dict[str, str]


class PublicationContractsResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    publication_contracts: list[PublicationContractModel]


class UiDescriptorsResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ui_descriptors: list[UiDescriptorContractModel]


class PublicationSemanticIndexEntryModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    publication: PublicationContractModel
    ui_descriptor_keys: list[str]
    supported_renderers: list[str]
    search_terms: list[str]
    summary: str


class PublicationSemanticIndexResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    publication_index: list[PublicationSemanticIndexEntryModel]
    query: str | None = None
    renderer: str | None = None
    ui_descriptor_key: str | None = None


class AssistantSourceModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    publication_key: str
    publication_display_name: str
    publication_index_path: str
    report_path: str | None = None
    summary: str
    rationale: str
    confidence_verdict: str | None = None
    freshness_state: str | None = None
    assessed_at: str | None = None


class AnswerConfidenceSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    overall_verdict: str | None
    stale_source_count: int
    total_source_count: int
    note: str | None = None


class AssistantAnswerResponseModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str
    requested_domain: str
    resolved_domain: str
    answer: str
    sources: list[AssistantSourceModel]
    evidence: dict[str, list[dict[str, Any]]]
    follow_up_questions: list[str]
    answer_confidence: AnswerConfidenceSummary | None = None


class HaRuntimeStatusModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool
    connected: bool


class HaMqttStatusModel(HaRuntimeStatusModel):
    last_publish_at: str | None = None
    publish_count: int
    entity_count: int
    static_entity_count: int
    contract_entity_count: int
    publication_keys: list[str]


class HaBridgeStatusModel(HaRuntimeStatusModel):
    last_sync_at: str | None = None
    reconnect_count: int


class HaActionsStatusModel(HaRuntimeStatusModel):
    last_dispatch_at: str | None = None
    dispatch_count: int
    error_count: int
    action_log_size: int
    tracked_policies: int
    approval_tracked_count: int = 0
    approval_pending_count: int = 0
    approval_approved_count: int = 0
    approval_dismissed_count: int = 0


class LocalUserModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_id: str
    username: str
    role: str
    enabled: bool
    created_at: str
    last_login_at: str | None = None
    auth_provider: str


class ServiceTokenModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token_id: str
    token_name: str
    role: str
    scopes: list[str]
    expires_at: str | None = None
    created_at: str
    last_used_at: str | None = None
    revoked_at: str | None = None
    revoked: bool
    expired: bool


class RunIssueModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str
    message: str
    column: str | None = None
    row_number: int | None = None


class FileOutcomeModel(BaseModel):
    """What a loan, budget, subscription or price file did, row by row."""

    model_config = ConfigDict(extra="forbid")

    new: int
    same: int
    changed: int
    messages: list[str]
    counts_nothing: bool = False


class PromotionResultModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    run_id: str | None = None
    facts_loaded: int
    marts_refreshed: list[str]
    publication_keys: list[str]
    skipped: bool
    skip_reason: str | None = None
    # Source asset the run was promoted for (configured ingestion only).
    source_asset_id: str | None = None
    file_outcome: FileOutcomeModel | None = None


class ImportChangeModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    seq: int | None = None
    action: Literal["imported", "taken_back", "brought_back"]
    actor: str | None = None
    at: str
    reason: str | None = None


class ImportHistoryEntryModel(ImportChangeModel):
    run_id: str
    file_name: str
    dataset_name: str
    can_take_back: bool
    can_bring_back: bool
    note: str | None = None
    # Accounts the file has bookings of.
    accounts: list[str] = Field(default_factory=list)


class ImportHistoryModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    entries: list[ImportHistoryEntryModel]
    # All lines there are; ``entries`` holds the newest.
    total: int
    # The household clock, to show the times on.
    timezone: str


class ImportStateModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    run_id: str
    file_name: str
    taken_back: bool
    can_take_back: bool
    can_bring_back: bool
    changes: list[ImportChangeModel]


class ImportChangeResultModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    run: ImportStateModel
    message: str
    # False: recorded, and the figures follow on their own.
    figures_updated: bool
    # Bookings that may be in two files; both count until somebody decides.
    undecided: int = 0


class ImportChangeMonthModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    month: str
    currency: str
    income_before: str
    income_after: str
    expense_before: str
    expense_after: str


class ImportPreviewMonthModel(ImportChangeMonthModel):
    # False: no account shows any day of the month, so its sums say nothing.
    known_before: bool
    known_after: bool
    # Accounts that do not show every day of it so far.
    missing_before: list[str]
    missing_after: list[str]


class ImportChangeDayModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    date: str
    currency: str
    in_before: str
    in_after: str
    out_before: str
    out_after: str


class ImportChangeHeadlineModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    label: str
    currency: str
    before: str
    after: str


class ImportChangePreviewModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    file_name: str
    rows_changed: int
    # Rows that another import has too.
    rows_unchanged: int
    # Rows that stay with another file's value.
    rows_replaced: int = 0
    months: list[ImportPreviewMonthModel]
    headline: list[ImportChangeHeadlineModel] = Field(default_factory=list)
    days: list[ImportChangeDayModel] = Field(default_factory=list)
    # Accounts that leave the calendar with this change, and that come back.
    accounts_gone: list[str] = Field(default_factory=list)
    accounts_added: list[str] = Field(default_factory=list)


class RecountedFileModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    run_id: str
    file_name: str


class OverlapRowModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: str
    booked_at: str
    payee: str
    amount: str
    currency: str
    file_name: str


class OverlapQuestionModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    row: OverlapRowModel
    # What it may be the same as, nearest day first.
    candidates: list[OverlapRowModel]
    # The key of the likeliest one; only a proposal.
    suggested: str | None = None
    # The proposal gives the right sums. If not there is none: a person has to say.
    certain: bool = False


class OverlapRowAnswerModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    row: str
    same_as: str | None = None


class OverlapNumberModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # If there were this many bookings, these are the answers to send.
    bookings: int
    answers: list[OverlapRowAnswerModel]


class OverlapRepeatedModel(BaseModel):
    """Equal amounts near the end of a file: only a person knows how many there were."""

    model_config = ConfigDict(extra="forbid")

    rows: list[OverlapRowModel]
    others: list[OverlapRowModel]
    choices: list[OverlapNumberModel]
    # The total is right with the right number, but perhaps not each month.
    months_open: bool


class OverlapPairModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    row: OverlapRowModel
    partner: OverlapRowModel
    why: Literal["same_day", "same_day_near_end", "near_day", "answered"]


class OverlapApartModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    row: OverlapRowModel
    others: list[OverlapRowModel]


class OverlapModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    run_id: str
    file_name: str
    # waiting: nothing of it counts yet. imported: it was, and counts now as another run.
    state: Literal["waiting", "imported", "taken_back", "counts"]
    imported_as: str | None = None
    # Its bookings that are here already, and those that are in no other file.
    already: int = 0
    # Its bookings that may count twice now, until somebody decides.
    undecided: int = 0
    new: int = 0
    questions: list[OverlapQuestionModel] = Field(default_factory=list)
    # Questions of the list above that one number answers together.
    repeated: list[OverlapRepeatedModel] = Field(default_factory=list)
    pairs: list[OverlapPairModel] = Field(default_factory=list)
    # Rows that somebody said are not the same as these others.
    apart: list[OverlapApartModel] = Field(default_factory=list)


class OverlapResultModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # The import that counts now, or that still waits.
    run_id: str
    state: Literal["waiting", "counts"]
    figures_updated: bool
    # Bookings that may be in two files; both count until somebody decides.
    undecided: int = 0


class RecountedBookingModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    booked_at: str
    account: str
    payee: str
    amount: str
    currency: str
    times_before: int
    times_after: int
    # The imports that have it.
    files: list[RecountedFileModel]


class RecountedMonthModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    month: str
    currency: str
    income_before: str
    income_after: str
    expense_before: str
    expense_after: str


class RecountModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    recount_id: str
    made_at: str
    bookings: list[RecountedBookingModel]
    months: list[RecountedMonthModel]


class RecountsModel(BaseModel):
    """What an update of the app counts differently, until somebody has seen it."""

    model_config = ConfigDict(extra="forbid")

    recounts: list[RecountModel]


class OpenOverlapModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    run_id: str
    file_name: str
    questions: int


class WaitingFileModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    run_id: str
    file_name: str
    bookings: int


class OpenOverlapsModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # These count, and some of their bookings perhaps twice.
    files: list[OpenOverlapModel]
    # Of these nothing counts until somebody decides.
    waiting: list[WaitingFileModel]


class OwnAccountTotalModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    currency: str
    amount: str


class OwnAccountOptionModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    account_id: str
    # Payments whose money in was found on this account.
    count: int
    totals: list[OwnAccountTotalModel]


class OwnAccountQuestionModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # The row of the first such payment: how the question is addressed.
    run_id: str
    row_number: int
    ends: str
    payee: str
    accounts: list[OwnAccountOptionModel]


class OwnAccountChangeModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    seq: int
    action: Literal["answered", "taken_back", "brought_back"]
    actor: str
    at: str
    # What was said; empty on a take-back.
    own: bool | None = None
    account_id: str | None = None


class OwnAccountNotFoundModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    booked_at: str
    amount: str
    currency: str
    payee: str


class OwnAccountAnswerModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    answer_id: str
    ends: str
    payee: str
    own: bool
    account_id: str | None = None
    taken_back: bool
    # No booking of the answered account counts now.
    no_file: bool
    changes: list[OwnAccountChangeModel]
    left_out_count: int
    left_out_totals: list[OwnAccountTotalModel]
    # Paid to the account, but its money in is not in the account's files.
    not_found: list[OwnAccountNotFoundModel]


class OwnAccountsModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    questions: list[OwnAccountQuestionModel]
    answers: list[OwnAccountAnswerModel]


class OwnAccountPreviewModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    months: list[ImportChangeMonthModel]


class OwnAccountResultModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    answer_id: str
    message: str
    figures_updated: bool


class RunModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    run_id: str
    source_name: str
    dataset_name: str
    file_name: str
    raw_path: str
    manifest_path: str
    sha256: str
    row_count: int
    header: list[str]
    status: str
    passed: bool
    issues: list[RunIssueModel]
    created_at: str
    context: dict[str, Any] | None = None
    recovery: dict[str, Any] | None = None
    # Saved and valid, but its rows have not reached the reports yet.
    awaiting_reports: bool = False
    taken_back: bool = False
    can_take_back: bool = False
    can_bring_back: bool = False
    # Who imported it, took it back or brought it back; oldest first.
    changes: list[ImportChangeModel] = []
    # Its stored file is missing or damaged, so taking it back can't be undone.
    file_unreadable: bool = False
    # The import in the way of this refused one; it can be taken back.
    blocked_by_run_id: str | None = None
    # What a loan, budget, subscription or price file did, row by row.
    file_outcome: FileOutcomeModel | None = None
    # "unreadable": that import's stored file can't be read; it is no duplicate.
    blocked_reason: str | None = None


class RunMutationResponseModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    run: RunModel
    promotion: PromotionResultModel | None = None


class ScheduleDispatchModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dispatch_id: str
    schedule_id: str
    target_kind: str
    target_ref: str
    enqueued_at: str
    status: str
    started_at: str | None = None
    completed_at: str | None = None
    run_ids: list[str]
    failure_reason: str | None = None
    worker_detail: str | None = None
    claimed_by_worker_id: str | None = None
    claimed_at: str | None = None
    claim_expires_at: str | None = None


class ScheduleDispatchResponseModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dispatch: ScheduleDispatchModel


class ConfiguredIngestionProcessResultModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ingestion_definition_id: str
    discovered_files: int
    processed_files: int
    rejected_files: int
    run_ids: list[str]


class ConfiguredIngestionProcessResponseModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    result: ConfiguredIngestionProcessResultModel
    promotions: list[PromotionResultModel] | None = None


class LocalUserResponseModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user: LocalUserModel


class ServiceTokenResponseModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    service_token: ServiceTokenModel


class ServiceTokenCreateResponseModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    service_token: ServiceTokenModel
    token_value: str


class TerminalCommandModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    usage: str
    description: str
    mutating: bool
    group: str = "general"


class TerminalCommandsResponseModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    commands: list[TerminalCommandModel]


class TerminalExecutionModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    command_name: str
    normalized_command: str
    status: str
    mutating: bool
    exit_code: int
    stdout_lines: list[str]
    stderr_lines: list[str]
    result: dict[str, Any]


class TerminalExecutionResponseModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    execution: TerminalExecutionModel


_STORAGE_TYPE_TO_PYTHON_TYPE: dict[str, Any] = {
    "DECIMAL": str,
    "DATE": str,
    "TIMESTAMP": str,
    "VARCHAR": str,
    "CHAR": str,
    "TEXT": str,
    "UUID": str,
    "INTEGER": int,
    "INT": int,
    "BIGINT": int,
    "SMALLINT": int,
    "TINYINT": int,
    "DOUBLE": float,
    "FLOAT": float,
    "REAL": float,
    "NUMERIC": float,
    "BOOLEAN": bool,
}


def _python_type_for_storage_type(storage_type: str) -> Any:
    normalized_type = storage_type.upper().replace(" NOT NULL", "").strip()
    base_type = normalized_type.split("(", maxsplit=1)[0].strip()
    return _STORAGE_TYPE_TO_PYTHON_TYPE.get(base_type, str)


def build_row_model(
    model_name: str,
    columns: Sequence[tuple[str, str]],
    *,
    nullable: bool = False,
) -> type[BaseModel]:
    """Row model for ``columns``.

    ``nullable=True`` keeps NOT NULL columns required but lets them be null:
    the shape of a dated snapshot row projected onto columns it predates.
    """
    fields: dict[str, tuple[Any, Any]] = {}
    for column_name, storage_type in columns:
        python_type = _python_type_for_storage_type(storage_type)
        if "NOT NULL" in storage_type.upper():
            fields[column_name] = (python_type | None, ...) if nullable else (python_type, ...)
        else:
            fields[column_name] = (python_type | None, None)
    return cast(type[BaseModel], create_model(model_name, __base__=BaseModel, **cast(Any, fields)))


def build_row_union_type(models: Sequence[type[BaseModel]]) -> Any:
    if not models:
        return dict[str, Any]
    if len(models) == 1:
        return models[0]
    return Union[tuple(models)]  # type: ignore[arg-type]


def build_rows_response_model(
    model_name: str,
    row_model: Any,
    extra_fields: Mapping[str, tuple[Any, Any]] | None = None,
) -> type[BaseModel]:
    fields: dict[str, tuple[Any, Any]] = {"rows": (list[row_model], ...)}
    for field_name, field_spec in (extra_fields or {}).items():
        fields[field_name] = field_spec
    return cast(type[BaseModel], create_model(model_name, __base__=BaseModel, **cast(Any, fields)))


def build_item_response_model(
    model_name: str,
    item_field_name: str,
    item_model: Any,
    extra_fields: Mapping[str, tuple[Any, Any]] | None = None,
) -> type[BaseModel]:
    fields: dict[str, tuple[Any, Any]] = {item_field_name: (item_model, ...)}
    for field_name, field_spec in (extra_fields or {}).items():
        fields[field_name] = field_spec
    return cast(type[BaseModel], create_model(model_name, __base__=BaseModel, **cast(Any, fields)))


def build_object_response_model(
    model_name: str,
    fields: Mapping[str, tuple[Any, Any]],
) -> type[BaseModel]:
    return cast(
        type[BaseModel],
        create_model(model_name, __base__=BaseModel, **cast(Any, dict(fields))),
    )


def publication_contract_model_from_dataclass(contract: PublicationContract) -> PublicationContractModel:
    return PublicationContractModel.model_validate(contract, from_attributes=True)


def ui_descriptor_model_from_dataclass(descriptor: UiDescriptorContract) -> UiDescriptorContractModel:
    return UiDescriptorContractModel.model_validate(descriptor, from_attributes=True)


def publication_column_model_from_dataclass(
    column: PublicationColumnContract,
) -> PublicationColumnContractModel:
    return PublicationColumnContractModel.model_validate(column, from_attributes=True)


def publication_semantic_index_entry_model_from_dataclass(
    entry: PublicationSemanticIndexEntry,
) -> PublicationSemanticIndexEntryModel:
    return PublicationSemanticIndexEntryModel(
        publication=publication_contract_model_from_dataclass(entry.publication),
        ui_descriptor_keys=list(entry.ui_descriptor_keys),
        supported_renderers=list(entry.supported_renderers),
        search_terms=list(entry.search_terms),
        summary=entry.summary,
    )


# ---------------------------------------------------------------------------
# Morning brief (Kotona B1) — GET /api/briefing
# ---------------------------------------------------------------------------

BriefSeverityLiteral = Literal["info", "notice", "warning", "critical"]
BriefClaimStatusLiteral = Literal["confirmed", "provisional", "withheld"]
BriefSectionStatusLiteral = Literal["ok", "attention", "degraded", "unavailable"]
BriefEvidenceKindLiteral = Literal["publication", "run", "source", "policy"]


class BriefEvidenceRefModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: BriefEvidenceKindLiteral
    ref: str
    label: str


class BriefConfidenceModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    publication_key: str | None
    verdict: str
    freshness_state: str
    completeness_pct: int | None
    validation_state: str
    completeness_state: str
    assessed_at: str | None


class BriefItemModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    item_id: str
    severity: BriefSeverityLiteral
    claim_status: BriefClaimStatusLiteral
    headline: str
    detail: str | None
    caveats: list[str]
    remediation: str | None
    confidence: BriefConfidenceModel | None
    evidence: list[BriefEvidenceRefModel]
    lineage_publication_key: str | None


class BriefSectionModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: str
    title: str
    order: int
    status: BriefSectionStatusLiteral
    summary: str
    publication_keys: list[str]
    items: list[BriefItemModel]


class BriefCountsModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    info: int
    notice: int
    warning: int
    critical: int
    confirmed: int
    provisional: int
    withheld: int


class MorningBriefResponseModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: str
    as_of: str
    timezone: str = Field(
        description=(
            "IANA zone of as_of and every date in the brief "
            "(HOMELAB_ANALYTICS_HOUSEHOLD_TIMEZONE)."
        )
    )
    generated_at: str
    content_hash: str
    headline: str
    overall_severity: BriefSeverityLiteral
    counts: BriefCountsModel
    sections: list[BriefSectionModel]
