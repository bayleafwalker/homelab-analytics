import Link from "next/link";

import { AwaitingReportsNotice } from "@/components/awaiting-reports-notice";
import { ResponsiveTable } from "@/components/responsive-table";
import {
  BlockedByNotice,
  FileOutcome,
  ImportChangeList,
  TakeBackButton,
  TakenBackNotice,
  UnreadableFileNotice
} from "@/components/take-back";
import { AppShell } from "@/components/app-shell";
import { ONBOARDING_SOURCES } from "@/lib/onboarding-sources";
import {
  getBlockingRun,
  getCurrentUser,
  getPublicationAudit,
  getRun,
  getSourceLineage,
  getTransformationAudit
} from "@/lib/backend";
import { roleOf } from "@/lib/role";

const DATASET_UPLOAD_PATH = Object.fromEntries(
  ONBOARDING_SOURCES.map((s) => [s.dataset, s.uploadPath])
);

function noticeCopy(notice) {
  switch (notice) {
    case "upload-created":
      return "Upload received. Review validation, lineage, and source remediation below.";
    case "import-finished":
      return "Import finished. The rows are in your reports.";
    case "retry-created":
      return "Retry landed successfully. Review the new run context and source freshness signals below.";
    default:
      return "";
  }
}

function errorCopy(error) {
  switch (error) {
    case "retry-server-fault":
      return "The server could not finish this import. Retrying will not help until the fault is fixed. The saved file is kept.";
    case "already-changed":
      return "This was already changed.";
    case "bring-back-refused":
      return "It can't be brought back. See why below.";
    case "bring-back-unreadable":
      return "It can't be brought back yet, because the stored file of another import can't be read.";
    case "file-unreadable":
      return "Nothing was changed. It can't be brought back, because its stored file can't be read.";
    case "change-failed":
      return "Nothing was changed. Try again.";
    case "retry-failed":
      return "Could not retry this run. Check the saved binding context and source freshness state.";
    default:
      return "";
  }
}

function contextEntries(context) {
  if (!context) {
    return [];
  }
  return Object.entries(context).filter(([, value]) => Boolean(value));
}

export default async function RunDetailPage(props) {
  const searchParams = await props.searchParams;
  const params = await props.params;
  const user = await getCurrentUser();
  const runId = params.runId;
  const [run, sourceLineage, publicationAudit, transformationAudit] = await Promise.all([
    getRun(runId),
    getSourceLineage({ runId }),
    getPublicationAudit({ runId }),
    getTransformationAudit(runId)
  ]);
  const transformationAuditColumns =
    transformationAudit.length > 0 ? Object.keys(transformationAudit[0]) : [];
  const notice = noticeCopy(searchParams?.notice);
  const error = errorCopy(searchParams?.error);
  const contextRows = contextEntries(run.context);
  // The household clock, so this page and History give the same times.
  const timeZone = run.timezone;
  const retrySupported = Boolean(run.recovery?.retry_supported);
  const canChange = roleOf(user) !== "reader";
  // Held for a person to look at; not a fault of the file.
  const held = !run.passed && run.blocked_reason === "needs_answers";
  const canRetry = retrySupported && canChange && !held && !run.taken_back && !run.file_unreadable;
  const blockedBy = await getBlockingRun(run.blocked_by_run_id || searchParams?.blocked_by);
  const blockedReason = run.blocked_by_run_id
    ? run.blocked_reason
    : searchParams?.error === "bring-back-unreadable"
      ? "unreadable"
      : null;
  const runFailed = !held && (run.status === "rejected" || run.status === "failed");
  const uploadPath = runFailed && run.dataset_name ? DATASET_UPLOAD_PATH[run.dataset_name] : null;

  return (
    <AppShell
      currentPath="/runs"
      user={user}
      title="Run Detail"
      eyebrow="Reader Access"
      lede="Run detail stays API-backed so operators can inspect validation, transformation lineage, and retry context. Source freshness remediation belongs on /sources, while publication trust stays in reporting surfaces."
    >
      <section className="stack">
        {notice ? <div className="successBanner">{notice}</div> : null}
        {error ? <div className="errorBanner">{error}</div> : null}
        <AwaitingReportsNotice run={run} canRetry={canRetry} />
        <TakenBackNotice run={run} canChange={canChange} />
        <UnreadableFileNotice run={run} />
        {held ? (
          <div className="panel section" data-testid="needs-answers">
            <p>
              Nothing of this file is imported yet. It shares bookings with other files, and somebody
              has to look at them first.
            </p>
            {canChange ? (
              <div className="buttonRow">
                <Link className="primaryButton inlineButton" href={`/runs/${run.run_id}/overlap`}>
                  Look at the shared bookings
                </Link>
              </div>
            ) : null}
          </div>
        ) : null}
        <BlockedByNotice
          blockedBy={blockedBy}
          reason={blockedReason}
          canChange={canChange}
          bringingBack={Boolean(run.taken_back)}
        />
        <FileOutcome outcome={run.file_outcome} />
        <div className="buttonRow">
          <Link className="ghostButton" href="/runs">
            Back to runs
          </Link>
          {canRetry && !run.awaiting_reports ? (
            <form action={`/runs/${run.run_id}/retry`} method="post">
              <button className="primaryButton inlineButton" type="submit">
                Retry run
              </button>
            </form>
          ) : null}
          {canChange && run.can_take_back ? (
            <TakeBackButton run={run} label="Take back" />
          ) : null}
          {canChange && run.passed && run.dataset_name === "account_transactions" ? (
            <Link className="ghostButton" href={`/runs/${run.run_id}/overlap`}>
              Shared bookings
            </Link>
          ) : null}
          {uploadPath ? (
            <Link className={canRetry ? "ghostButton" : "primaryButton"} href={uploadPath}>
              {blockedReason === "unreadable" ? "Upload this file again" : "Upload corrected file"}
            </Link>
          ) : null}
          {runFailed ? (
            <Link className="ghostButton" href="/sources">
              Source remediation
            </Link>
          ) : null}
        </div>

        <article className="panel section">
          <div className="sectionHeader">
            <div>
              <div className="eyebrow">Run</div>
              <h2>{run.run_id}</h2>
            </div>
            <span className={`statusPill status-${held ? "landed" : run.status}`}>
              {held ? "waiting for you" : run.status}
            </span>
          </div>
          <div className="metaGrid">
            <div className="metaItem">
              <div className="metricLabel">Source</div>
              <div>{run.source_name}</div>
            </div>
            <div className="metaItem">
              <div className="metricLabel">Dataset</div>
              <div>{run.dataset_name}</div>
            </div>
            <div className="metaItem">
              <div className="metricLabel">File</div>
              <div>{run.file_name}</div>
            </div>
            <div className="metaItem">
              <div className="metricLabel">Rows</div>
              <div>{run.row_count}</div>
            </div>
            <div className="metaItem">
              <div className="metricLabel">Created</div>
              <div>{run.created_at}</div>
            </div>
            <div className="metaItem">
              <div className="metricLabel">Passed</div>
              <div>{run.passed ? "true" : "false"}</div>
            </div>
            <div className="metaItem spanTwo">
              <div className="metricLabel">Raw path</div>
              <div className="muted">{run.raw_path}</div>
            </div>
            <div className="metaItem spanTwo">
              <div className="metricLabel">Manifest path</div>
              <div className="muted">{run.manifest_path}</div>
            </div>
            <div className="metaItem spanTwo">
              <div className="metricLabel">SHA-256</div>
              <div className="muted">{run.sha256}</div>
            </div>
            <div className="metaItem spanTwo">
              <div className="metricLabel">Recovery</div>
              <div className="muted">
                {run.file_unreadable
                  ? "Not possible: its stored file can't be read."
                  : retrySupported
                  ? `Retry supported via ${run.recovery.retry_kind}.`
                  : run.recovery?.reason || "Retry metadata is not available for this run."}
              </div>
            </div>
          </div>
        </article>

        {run.passed ? (
          <article className="panel section">
            <div className="sectionHeader">
              <div>
                <div className="eyebrow">History</div>
                <h2>What was done with this file</h2>
              </div>
            </div>
            <ImportChangeList run={run} timeZone={timeZone} />
            {run.can_take_back || run.can_bring_back ? null : (
              <div className="muted">This kind of import can&apos;t be taken back yet.</div>
            )}
          </article>
        ) : null}

        <section className="layout">
          <article className="panel section">
            <div className="sectionHeader">
              <div>
                <div className="eyebrow">Control Plane</div>
                <h2>Saved run context</h2>
              </div>
            </div>
            {contextRows.length === 0 ? (
              <div className="empty">No control-plane binding context was recorded for this run.</div>
            ) : (
              <div className="metaGrid">
                {contextRows.map(([key, value]) => (
                  <div className="metaItem" key={key}>
                    <div className="metricLabel">{key.replaceAll("_", " ")}</div>
                    <div>{value}</div>
                  </div>
                ))}
              </div>
            )}
          </article>

          <article className="panel section">
            <div className="sectionHeader">
              <div>
                <div className="eyebrow">Validation</div>
                <h2>Issues</h2>
              </div>
            </div>
            {run.issues.length === 0 ? (
              <div className="empty">No issues recorded for this run.</div>
            ) : (
              <ResponsiveTable
                label="Issues"
                rows={run.issues}
                rowKey={(issue, index) => `${run.run_id}-${index}-${issue.code}`}
                columns={[
                  { key: "code", header: "Code", primary: true },
                  { key: "message", header: "Message" },
                  { key: "column", header: "Column", cell: (issue) => issue.column || "n/a" },
                  { key: "row_number", header: "Row", cell: (issue) => issue.row_number || "n/a" },
                ]}
              />
            )}
          </article>
        </section>

        <section className="layout">
          <article className="panel section">
            <div className="sectionHeader">
              <div>
                <div className="eyebrow">Payload</div>
                <h2>Header</h2>
              </div>
            </div>
            {run.header.length === 0 ? (
              <div className="empty">No header metadata recorded.</div>
            ) : (
              <div className="metaGrid">
                {run.header.map((column) => (
                  <div className="metaItem" key={column}>
                    <div className="metricLabel">Column</div>
                    <div>{column}</div>
                  </div>
                ))}
              </div>
            )}
          </article>

          <article className="panel section">
            <div className="sectionHeader">
              <div>
                <div className="eyebrow">Transformation</div>
                <h2>Lineage</h2>
              </div>
            </div>
            {sourceLineage.length === 0 ? (
              <div className="empty">No lineage recorded for this run yet.</div>
            ) : (
              <ResponsiveTable
                label="Lineage"
                rows={sourceLineage}
                rowKey="lineage_id"
                columns={[
                  { key: "target_name", header: "Target", primary: true },
                  { key: "target_layer", header: "Layer" },
                  { key: "target_kind", header: "Kind" },
                  { key: "row_count", header: "Rows", align: "end", cell: (record) => record.row_count || "n/a" },
                ]}
              />
            )}
          </article>
        </section>

        <article className="panel section">
          <div className="sectionHeader">
            <div>
              <div className="eyebrow">Transformation</div>
              <h2>Audit</h2>
            </div>
          </div>
          {transformationAudit.length === 0 ? (
            <div className="empty">No transformation audit rows recorded for this run.</div>
          ) : (
            <ResponsiveTable
              label="Audit"
              rows={transformationAudit}
              rowKey={(record, index) => `${record.input_run_id || run.run_id}-${index}`}
              columns={transformationAuditColumns.map((column, position) => ({
                key: column,
                header: column.replaceAll("_", " "),
                primary: position === 0,
                cell: (record) => record[column] ?? "n/a",
              }))}
            />
          )}
        </article>

        <article className="panel section">
          <div className="sectionHeader">
            <div>
              <div className="eyebrow">Publication</div>
              <h2>Published relations</h2>
            </div>
          </div>
          {publicationAudit.length === 0 ? (
            <div className="empty">No publication audit rows recorded for this run.</div>
          ) : (
            <ResponsiveTable
              label="Published relations"
              rows={publicationAudit}
              rowKey="publication_audit_id"
              columns={[
                { key: "publication_key", header: "Publication", primary: true },
                { key: "relation_name", header: "Relation" },
                { key: "status", header: "Status" },
                { key: "published_at", header: "Published at" },
              ]}
            />
          )}
        </article>
      </section>
    </AppShell>
  );
}
