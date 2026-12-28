import Link from "next/link";
import { notFound } from "next/navigation";

import { AwaitingReportsNotice } from "@/components/awaiting-reports-notice";
import { ForgetDrafts } from "@/components/forget-drafts";
import { OwnAccountNotice } from "@/components/own-accounts";
import {
  BlockedByNotice,
  FileOutcome,
  TakeBackButton,
  TakenBackNotice,
  UnreadableFileNotice
} from "@/components/take-back";
import { AppShell } from "@/components/app-shell";
import { AttentionItems } from "@/components/attention-items";
import { latestMonthRows, splitByCurrency, sumField } from "@/lib/currency-groups";
import { formatMoney } from "@/lib/format";
import {
  getBlockingRun,
  getCurrentUser,
  getOwnAccounts,
  getMonthlyCashflow,
  getOpenOverlaps,
  getPublicationAudit,
  getRecurringCostBaseline,
  getRun,
  getAffordabilityRatios,
  getAttentionItems,
} from "@/lib/backend";
import { roleOf } from "@/lib/role";

function formatDatasetLabel(datasetName) {
  if (!datasetName) return "Unknown dataset";
  return datasetName
    .replace(/_/g, " ")
    .replace(/\b\w/g, (c) => c.toUpperCase());
}

export default async function IngestSummaryPage(props) {
  const params = await props.params;
  const user = await getCurrentUser();
  const runId = params.runId;

  let run;
  try {
    run = await getRun(runId);
  } catch {
    notFound();
  }
  if (!run) notFound();

  const [publicationAudit, cashflowRows, recurringBaseline, affordabilityRatios, attentionItems, overlaps] =
    await Promise.all([
      getPublicationAudit({ runId }),
      getMonthlyCashflow(),
      getRecurringCostBaseline(),
      getAffordabilityRatios(),
      getAttentionItems(),
      getOpenOverlaps(),
    ]);

  // Newest month: one row per currency, never a single arbitrary one.
  const latestCashflowRows = latestMonthRows(cashflowRows, "booking_month");
  const latestCashflow = latestCashflowRows[0];
  const publishedRelations = publicationAudit.filter(
    (r) => r.status === "published" || r.status === "refreshed"
  );
  const canChange = roleOf(user) !== "reader";
  const { questions: ownQuestions } = await getOwnAccounts();
  const blockedBy = await getBlockingRun(run.blocked_by_run_id);
  const countsNothing = Boolean(run.file_outcome?.counts_nothing);
  const runSucceeded =
    !countsNothing &&
    (run.status === "landed" || run.status === "promoted") &&
    !run.awaiting_reports &&
    !run.taken_back;

  return (
    <AppShell
      currentPath="/upload"
      user={user}
      title="Ingest Summary"
      eyebrow="Upload Received"
      lede={
        countsNothing
          ? "Your file is saved, but none of its rows count."
          : run.awaiting_reports
          ? "Your file is saved but has not been imported yet."
          : "Your file has been processed. Here is a summary of what arrived and what it populated in the operating picture."
      }
    >
      <section className="stack">
        <ForgetDrafts overlaps={overlaps} />
        <AwaitingReportsNotice run={run} canRetry={roleOf(user) !== "reader"} />
        <TakenBackNotice run={run} canChange={canChange} />
        <UnreadableFileNotice run={run} />
        <BlockedByNotice blockedBy={blockedBy} reason={run.blocked_reason} canChange={canChange} />
        <FileOutcome outcome={run.file_outcome} />
        <OwnAccountNotice questions={ownQuestions} />
        {/* Finance operator loop: a landed upload hands off to the monthly
            finance view; a failed one hands off to run remediation. */}
        <div className="buttonRow">
          {runSucceeded ? (
            <Link className="primaryButton" href="/reports">
              Open monthly finance
            </Link>
          ) : (
            <Link className="primaryButton" href={`/runs/${runId}`}>
              Inspect run and remediate
            </Link>
          )}
          {canChange && run.can_take_back ? (
            <TakeBackButton run={run} label="Take back" />
          ) : null}
          <Link className="ghostButton" href="/sources">
            Source freshness
          </Link>
          <Link className="ghostButton" href="/upload">
            Upload another file
          </Link>
        </div>

        <article className="panel section">
          <div className="sectionHeader">
            <div>
              <div className="eyebrow">Ingestion run</div>
              <h2>{formatDatasetLabel(run.dataset_name)}</h2>
            </div>
            <span className={`statusPill status-${run.status}`}>{run.status}</span>
          </div>
          <div className="metaGrid">
            <div className="metaItem">
              <div className="metricLabel">Dataset</div>
              <div>{formatDatasetLabel(run.dataset_name)}</div>
            </div>
            <div className="metaItem">
              <div className="metricLabel">File</div>
              <div>{run.file_name || "—"}</div>
            </div>
            <div className="metaItem">
              <div className="metricLabel">Rows ingested</div>
              <div>{run.row_count ?? "—"}</div>
            </div>
            <div className="metaItem">
              <div className="metricLabel">Source</div>
              <div>{run.source_name || "—"}</div>
            </div>
            <div className="metaItem">
              <div className="metricLabel">Processed at</div>
              <div>{run.created_at ? new Date(run.created_at).toLocaleString() : "—"}</div>
            </div>
            <div className="metaItem">
              <div className="metricLabel">Validation</div>
              <div>
                {run.issues?.length > 0 ? (
                  <span className="warnText">{run.issues.length} issue(s)</span>
                ) : (
                  <span style={{ color: "var(--ok)" }}>Clean</span>
                )}
              </div>
            </div>
          </div>
          {!runSucceeded && run.issues?.length > 0 && (
            <div className="stack compactStack" style={{ marginTop: "12px" }}>
              <div className="metricLabel">Validation issues</div>
              {run.issues.slice(0, 4).map((issue, i) => (
                <div key={i} className="muted" style={{ fontSize: "0.85rem" }}>
                  {issue.code}: {issue.message}
                </div>
              ))}
              {run.issues.length > 4 && (
                <Link className="inlineLink" href={`/runs/${runId}`}>
                  View all {run.issues.length} issues
                </Link>
              )}
            </div>
          )}
        </article>

        {publishedRelations.length > 0 && (
          <article className="panel section">
            <div className="sectionHeader">
              <div>
                <div className="eyebrow">Publications refreshed</div>
                <h2>What this upload populated</h2>
              </div>
            </div>
            <div className="entityList">
              {publishedRelations.map((record) => (
                <article className="entityCard" key={record.publication_audit_id}>
                  <div className="entityHeader">
                    <div>
                      <div className="metricLabel">{record.publication_key}</div>
                      <h3>{record.relation_name}</h3>
                    </div>
                    <span className="statusPill status-landed">{record.status}</span>
                  </div>
                </article>
              ))}
            </div>
          </article>
        )}

        {runSucceeded && (
          <section className="cards">
            <article className="panel section">
              <div className="eyebrow">Cashflow snapshot</div>
              <h3 style={{ margin: "4px 0 8px" }}>
                {latestCashflow
                  ? `${latestCashflow.booking_month}: net ${latestCashflowRows
                      .map((r) => formatMoney(r.net, r.currency))
                      .join(" · ")}`
                  : "No cashflow data yet"}
              </h3>
              {latestCashflowRows.map((r) => (
                <div className="muted" style={{ fontSize: "0.85rem" }} key={r.currency}>
                  {r.currency}: income {formatMoney(r.income, r.currency)} &nbsp;·&nbsp; expense{" "}
                  {formatMoney(r.expense, r.currency)}
                </div>
              ))}
              <div style={{ marginTop: "12px" }}>
                <Link className="inlineLink" href="/reports">
                  Open monthly finance
                </Link>
              </div>
            </article>

            {recurringBaseline.length > 0 && (
              <article className="panel section">
                <div className="eyebrow">Recurring baseline</div>
                <h3 style={{ margin: "4px 0 8px" }}>
                  {recurringBaseline.length} committed costs
                </h3>
                <div className="muted" style={{ fontSize: "0.85rem" }}>
                  Total:{" "}
                  {splitByCurrency(recurringBaseline)
                    .map((g) => formatMoney(sumField(g.rows, "monthly_amount"), g.currency))
                    .join(" · ")}{" "}
                  / mo
                </div>
                <div style={{ marginTop: "12px" }}>
                  <Link className="inlineLink" href="/costs">
                    Cost model
                  </Link>
                </div>
              </article>
            )}

            {affordabilityRatios.length > 0 && (
              <article className="panel section">
                <div className="eyebrow">Affordability</div>
                <h3 style={{ margin: "4px 0 8px" }}>
                  {affordabilityRatios.length} ratio(s) updated
                </h3>
                <div className="stack compactStack">
                  {affordabilityRatios.slice(0, 2).map((r) => (
                    <div key={`${r.ratio_name}-${r.currency}`} style={{ fontSize: "0.85rem" }}>
                      <span className="muted">
                        {r.ratio_name.replace(/_/g, " ")} ({r.currency}):{" "}
                      </span>
                      {(Number(r.ratio) * 100).toFixed(1)}%
                    </div>
                  ))}
                </div>
                <div style={{ marginTop: "12px" }}>
                  <Link className="inlineLink" href="/reports#expense-shock">
                    Expense shock handoff
                  </Link>
                </div>
              </article>
            )}
          </section>
        )}

        {attentionItems.length > 0 && runSucceeded && (
          <article className="panel section">
            <div className="sectionHeader">
              <div>
                <div className="eyebrow">Attention</div>
                <h2>Items to review after this upload</h2>
              </div>
              <Link className="inlineLink" href="/review">
                See all
              </Link>
            </div>
            <AttentionItems items={attentionItems.slice(0, 5)} />
          </article>
        )}

        <div className="buttonRow">
          <Link className="ghostButton" href={`/runs/${runId}`}>
            Full run detail
          </Link>
          <Link className="ghostButton" href="/sources">
            Source freshness
          </Link>
          <Link className="ghostButton" href="/reports#expense-shock">
            Expense shock handoff
          </Link>
          <Link className="ghostButton" href="/onboarding">
            Onboarding
          </Link>
        </div>
      </section>
    </AppShell>
  );
}
