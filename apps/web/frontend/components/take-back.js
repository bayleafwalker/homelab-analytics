import Link from "next/link";
import React from "react";

const ACTIONS = { taken_back: "Taken back", brought_back: "Brought back", imported: "Imported" };

/**
 * One button. The id is made when the page is drawn, so a double click or a
 * reload of the answer is one change.
 */
export function ImportChangeButton({ runId, action, label, primary = false }) {
  return (
    <form action={`/runs/${runId}/${action}`} method="post">
      <input type="hidden" name="request_id" value={crypto.randomUUID()} />
      <button className={primary ? "primaryButton inlineButton" : "ghostButton"} type="submit">
        {label}
      </button>
    </form>
  );
}

function uploadHref(run) {
  const header = run.header || [];
  return header.length && !header.includes("booked_at")
    ? "/upload"
    : "/upload#upload-account-transactions";
}

/** What a loan, budget, subscription or price file did, row by row. */
export function FileOutcome({ outcome }) {
  if (!outcome?.messages?.length) return null;
  return (
    <div className="panel section" data-testid="file-outcome">
      {outcome.messages.map((message) => (
        <p key={message}>{message}</p>
      ))}
    </div>
  );
}

/** Shown on a run that was taken back. */
export function TakenBackNotice({ run, canChange }) {
  if (!run?.taken_back) return null;
  return (
    <div className="successBanner" role="status" data-testid="taken-back">
      <p>Taken back. Its rows are not in your figures. The file is kept.</p>
      {canChange && run.can_bring_back ? (
        <div className="buttonRow">
          <Link className="ghostButton" href={uploadHref(run)}>
            Upload a file again
          </Link>
          <ImportChangeButton runId={run.run_id} action="bring-back" label="Bring it back" />
        </div>
      ) : null}
    </div>
  );
}

/** Shown on a refused run: the import in the way can be taken back. */
export function BlockedByNotice({ blockedBy, canChange, bringingBack = false }) {
  if (!blockedBy || blockedBy.taken_back) return null;
  return (
    <div className="panel section" data-testid="blocked-by">
      <p>
        {bringingBack ? "In the way: " : "Already imported in "}
        <Link className="inlineLink" href={`/runs/${blockedBy.run_id}`}>
          {blockedBy.file_name}
        </Link>
        {bringingBack
          ? ". Take that one back first, then bring this one back."
          : ". If that import was the mistake, take it back and upload this file again."}
      </p>
      {canChange && blockedBy.can_take_back ? (
        <ImportChangeButton
          runId={blockedBy.run_id}
          action="take-back"
          label="Take back that import"
        />
      ) : null}
    </div>
  );
}

export function formatWhen(value) {
  return new Date(value).toLocaleString("en-GB", { dateStyle: "medium", timeStyle: "short" });
}

/** Who imported it, took it back and brought it back. */
export function ImportChangeList({ run }) {
  const changes = run?.changes || [];
  return (
    <ul className="stack compactStack" data-testid="import-changes">
      {changes[0]?.action === "imported" ? null : (
        <li>Imported {formatWhen(run.created_at)}. Who did it was not kept then.</li>
      )}
      {changes.map((change) => (
        <li key={change.seq}>
          {ACTIONS[change.action]} {formatWhen(change.at)} by {change.actor}
          {change.reason ? `: ${change.reason}` : ""}
        </li>
      ))}
    </ul>
  );
}

export function actionLabel(action) {
  return ACTIONS[action] || action;
}
