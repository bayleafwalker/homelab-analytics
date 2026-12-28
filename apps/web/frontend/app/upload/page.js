import Link from "next/link";
import { redirect } from "next/navigation";

import { AppShell } from "@/components/app-shell";
import { ForgetDrafts } from "@/components/forget-drafts";
import { BlockedByNotice } from "@/components/take-back";
import { UploadDetectionWizard } from "@/components/upload-detection-wizard";
import {
  getBlockingRun,
  getCurrentUser,
  getKnownAccounts,
  getOpenOverlaps,
  getSourceAssets
} from "@/lib/backend";
import { roleOf } from "@/lib/role";

function errorCopy(error) {
  switch (error) {
    case "account-upload-failed":
      return "Account-transaction upload failed.";
    case "subscription-upload-failed":
      return "Subscription upload failed.";
    case "contract-price-upload-failed":
      return "Contract-price upload failed.";
    case "budget-upload-failed":
      return "Budget upload failed.";
    case "loan-upload-failed":
      return "Loan repayment upload failed.";
    case "ha-upload-failed":
      return "HA states upload failed.";
    case "configured-upload-failed":
      return "Configured upload failed.";
    default:
      return "";
  }
}

function parseFeedback(encodedFeedback) {
  if (!encodedFeedback) {
    return null;
  }
  try {
    return JSON.parse(
      Buffer.from(String(encodedFeedback), "base64url").toString("utf-8")
    );
  } catch {
    return null;
  }
}

function renderIssueLocation(issue) {
  const parts = [];
  if (issue?.column) {
    parts.push(`column ${issue.column}`);
  }
  if (issue?.row_number) {
    parts.push(`row ${issue.row_number}`);
  }
  return parts.join(" / ");
}

// Each card is addressable as /upload#upload-<dataset> so remediation links
// (Sources, run detail) land on the right form instead of the POST handler.
function uploadCardAnchor(action) {
  return action.replace(/^\//, "").replace(/\//g, "-");
}

const CANNOT_BE_TAKEN_BACK =
  "This kind of import can't be taken back yet. Check the file before you upload it.";

function UploadCard({ eyebrow, title, action, description, takeBack = CANNOT_BE_TAKEN_BACK, children }) {
  return (
    <article className="panel section" id={uploadCardAnchor(action)}>
      <div className="sectionHeader">
        <div>
          <div className="eyebrow">{eyebrow}</div>
          <h2>{title}</h2>
        </div>
      </div>
      <div className="muted">{description}</div>
      <div className="muted">{takeBack}</div>
      <form className="formGrid threeCol" action={action} method="post" encType="multipart/form-data">
        <div className="field spanTwo">
          <label htmlFor={`${action}-source-name`}>Source name</label>
          <input
            id={`${action}-source-name`}
            name="source_name"
            type="text"
            defaultValue="manual-upload"
            required
          />
        </div>
        <div className="field">
          <label htmlFor={`${action}-file`}>File (CSV, XLSX or JSON)</label>
          <input id={`${action}-file`} name="file" type="file" accept=".csv,.xlsx,.json,text/csv,application/json" required />
        </div>
        {children}
        <button className="primaryButton inlineButton" type="submit">
          Upload file
        </button>
      </form>
    </article>
  );
}

export default async function UploadPage(props) {
  const searchParams = await props.searchParams;
  const user = await getCurrentUser();
  if (roleOf(user) === "reader") {
    redirect("/");
  }
  const sourceAssets = await getSourceAssets({ includeArchived: true });
  const activeSourceAssets = sourceAssets.filter(
    (record) => record.enabled && !record.archived
  );
  const knownAccounts = await getKnownAccounts();
  const overlaps = await getOpenOverlaps();
  const feedback = parseFeedback(searchParams?.feedback);
  const blockedBy = await getBlockingRun(feedback?.blockedByRunId);
  const error = errorCopy(searchParams?.error || feedback?.errorCode);

  return (
    <AppShell
      currentPath="/upload"
      user={user}
      title="Manual Uploads"
      eyebrow="Operator Access"
      lede="Browser uploads stay API-backed. Built-in datasets and configured source assets land through the same ingest contracts the worker and CLI already use."
    >
      <datalist id="known-accounts">
        {knownAccounts.map((account) => (
          <option key={account} value={account} />
        ))}
      </datalist>
      <section className="stack">
        <ForgetDrafts overlaps={overlaps} />
        <UploadDetectionWizard activeSourceAssets={activeSourceAssets} />

        {error ? (
          <article className="panel section">
            <div className="errorBanner">{error}</div>
            <BlockedByNotice blockedBy={blockedBy} reason={feedback?.blockedReason} canChange />
            {feedback ? (
              <div className="stack compactStack">
                {feedback.detail ? <div className="muted">{feedback.detail}</div> : null}
                {feedback.runId ? (
                  <div className="muted">
                    Run recorded:{" "}
                    <Link className="inlineLink" href={`/runs/${feedback.runId}`}>
                      {feedback.runId}
                    </Link>
                  </div>
                ) : null}
                {feedback.datasetName || feedback.fileName || feedback.sourceName ? (
                  <div className="metaGrid">
                    {feedback.datasetName ? (
                      <div className="metaItem">
                        <div className="metricLabel">Dataset</div>
                        <div>{feedback.datasetName}</div>
                      </div>
                    ) : null}
                    {feedback.fileName ? (
                      <div className="metaItem">
                        <div className="metricLabel">File</div>
                        <div>{feedback.fileName}</div>
                      </div>
                    ) : null}
                    {feedback.sourceName ? (
                      <div className="metaItem">
                        <div className="metricLabel">Source</div>
                        <div>{feedback.sourceName}</div>
                      </div>
                    ) : null}
                    {feedback.status ? (
                      <div className="metaItem">
                        <div className="metricLabel">API status</div>
                        <div>{feedback.status}</div>
                      </div>
                    ) : null}
                  </div>
                ) : null}
                {Array.isArray(feedback.issues) && feedback.issues.length > 0 ? (
                  <div className="stack compactStack">
                    <div className="metricLabel">Validation issues</div>
                    <div className="entityList">
                      {feedback.issues.map((issue, index) => (
                        <article
                          className="entityCard"
                          key={`${issue.code}-${issue.column || "general"}-${index}`}
                        >
                          <div className="entityHeader">
                            <div>
                              <div className="metricLabel">{issue.code}</div>
                              <h3>{issue.message}</h3>
                            </div>
                            {renderIssueLocation(issue) ? (
                              <span className="statusPill status-rejected">
                                {renderIssueLocation(issue)}
                              </span>
                            ) : null}
                          </div>
                        </article>
                      ))}
                    </div>
                  </div>
                ) : null}
              </div>
            ) : null}
          </article>
        ) : null}

        <section className="cards uploadCards">
          <UploadCard
            eyebrow="Built-In Domain"
            title="Account transactions"
            action="/upload/account-transactions"
            description="Direct browser upload into the household account-transactions landing contract."
            takeBack="You can take this import back afterwards."
          >
            <div className="field">
              <label htmlFor="account-card-account">Account (needed for OP exports)</label>
              <input id="account-card-account" name="account_id" type="text" list="known-accounts" />
            </div>
          </UploadCard>
          <UploadCard
            eyebrow="Built-In Domain"
            title="Subscriptions"
            action="/upload/subscriptions"
            takeBack="You can take this import back afterwards."
            description="Upload a subscription export and let the API validate and promote it."
          />
          <UploadCard
            eyebrow="Built-In Domain"
            title="Contract prices"
            action="/upload/contract-prices"
            takeBack="You can take this import back afterwards."
            description="Upload current contract-price snapshots through the built-in price contract."
          />
          <UploadCard
            eyebrow="Built-In Domain"
            title="Budgets"
            action="/upload/budgets"
            takeBack="You can take this import back afterwards."
            description="Upload budget targets (name, category, period type, target amount, currency)."
          />
          <UploadCard
            eyebrow="Built-In Domain"
            title="Loan repayments"
            action="/upload/loan-repayments"
            takeBack="You can take this import back afterwards."
            description="Upload repayments with each loan's details: loan_id, loan_name, lender, principal, annual_rate, term_months, start_date, repayment_date, payment_amount, currency."
          />
          <UploadCard
            eyebrow="Built-In Domain"
            title="HA States"
            action="/upload/ha-states"
            description="Upload a Home Assistant /api/states JSON export to ingest entity state snapshots."
          />
        </section>

        {activeSourceAssets.length === 0 ? (
          <div className="empty">
            No active source assets are available yet. Register a source asset under Control before
            using configured browser uploads.
          </div>
        ) : (
          <UploadCard
            eyebrow="Configured Asset"
            title="Configured CSV upload"
            action="/upload/configured-csv"
            takeBack="Account, loan, budget, subscription and price files can be taken back afterwards; other kinds can't yet."
            description="Use a saved source asset binding so the browser upload lands with the same contract and mapping versions as your scheduled or file-drop ingestion path."
          >
            <div className="field">
              <label htmlFor="configured-source-asset">Source asset</label>
              <select id="configured-source-asset" name="source_asset_id" required defaultValue="">
                <option value="" disabled>
                  Select source asset
                </option>
                {activeSourceAssets.map((record) => (
                  <option key={record.source_asset_id} value={record.source_asset_id}>
                    {record.source_asset_id}
                  </option>
                ))}
              </select>
            </div>
          </UploadCard>
        )}
      </section>
    </AppShell>
  );
}
