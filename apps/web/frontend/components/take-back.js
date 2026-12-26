import Link from "next/link";
import React from "react";

const ACTIONS = { taken_back: "Taken back", brought_back: "Brought back", imported: "Imported" };

/**
 * One button. The id is made when the page is drawn, so a double click or a
 * reload of the answer is one change.
 */
export function ImportChangeButton({ runId, action, label, primary = false, lang }) {
  return (
    <form action={`/runs/${runId}/${action}`} method="post">
      <input type="hidden" name="request_id" value={crypto.randomUUID()} />
      {lang ? <input type="hidden" name="lang" value={lang} /> : null}
      <button className={primary ? "primaryButton inlineButton" : "ghostButton"} type="submit">
        {label}
      </button>
    </form>
  );
}

function isAccountFile(run) {
  const header = run.header || [];
  return !header.length || header.includes("booked_at");
}

function uploadHref(run) {
  return isAccountFile(run) ? "/upload#upload-account-transactions" : "/upload";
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

const MOVE_GUIDE =
  "https://github.com/bayleafwalker/homelab-analytics/blob/main/infra/examples/README.md#coming-from-the-minio-example";

/** What to do about a stored file that can't be read, best first. */
export function WaysToPutFilesBack() {
  return (
    <ol>
      <li>
        If you used MinIO or S3 storage before, copy the files from the old volume:{" "}
        <a className="inlineLink" href={MOVE_GUIDE}>
          how to copy them
        </a>
        .
      </li>
      <li>Otherwise restore the files from a backup.</li>
    </ol>
  );
}

/** One click, except when it can't be undone: then the page that says so. */
export function TakeBackButton({ run, label }) {
  if (!run.file_unreadable) {
    return <ImportChangeButton runId={run.run_id} action="take-back" label={label} />;
  }
  return (
    <Link className="ghostButton" href={`/runs/${run.run_id}/change`}>
      Take back, without a way to undo it
    </Link>
  );
}

/** Shown on an import that counts while its stored file can't be read. */
export function UnreadableFileNotice({ run }) {
  if (!run?.file_unreadable || run.taken_back) return null;
  return (
    <div className="panel section" data-testid="file-unreadable">
      <p>
        The stored file of this import can&apos;t be read.{" "}
        {isAccountFile(run)
          ? `${run.awaiting_reports ? "" : "What it added is still in your figures. "}New account imports may be refused until the file is back.`
          : "None of its rows are in your figures."}
      </p>
      <WaysToPutFilesBack />
    </div>
  );
}

function UnreadableImportNotice({ blockedBy, canChange }) {
  const file = (
    <Link className="inlineLink" href={`/runs/${blockedBy.run_id}`}>
      {blockedBy.file_name}
    </Link>
  );
  if (!blockedBy.file_unreadable) {
    return (
      <div className="panel section" data-testid="blocked-by-unreadable">
        <p>The stored file of {file} could not be read then. It can be read now: try again.</p>
      </div>
    );
  }
  return (
    <div className="panel section" data-testid="blocked-by-unreadable">
      <p>
        The stored file of an earlier import, {file}, can&apos;t be read. So nobody can tell whether
        bookings would count twice, and nothing was changed. Put the file back, then try again:
      </p>
      <WaysToPutFilesBack />
      {canChange && blockedBy.can_take_back ? (
        <>
          <p>
            Last resort, only if the file is gone for good or was wrong from the start: take that
            import back. What it added leaves your figures, and without a readable file that
            can&apos;t be undone.
          </p>
          <TakeBackButton run={blockedBy} />
        </>
      ) : null}
    </div>
  );
}

/** Shown on a run that was taken back. */
export function TakenBackNotice({ run, canChange }) {
  if (!run?.taken_back) return null;
  if (run.file_unreadable) {
    return (
      <div className="panel section" role="status" data-testid="taken-back">
        <p>
          Taken back. Its rows are not in your figures. Its stored file can&apos;t be read, so it
          can&apos;t be brought back until the file is there again:
        </p>
        <WaysToPutFilesBack />
      </div>
    );
  }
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
export function BlockedByNotice({ blockedBy, reason, canChange, bringingBack = false }) {
  if (!blockedBy || blockedBy.taken_back) return null;
  if (reason === "unreadable") {
    return <UnreadableImportNotice blockedBy={blockedBy} canChange={canChange} />;
  }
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
        <TakeBackButton run={blockedBy} label="Take back that import" />
      ) : null}
    </div>
  );
}

export function formatWhen(value, timeZone) {
  return new Date(value).toLocaleString("en-GB", { dateStyle: "medium", timeStyle: "short", timeZone });
}

/** Who imported it, took it back and brought it back. */
export function ImportChangeList({ run, timeZone }) {
  const changes = run?.changes || [];
  return (
    <ul className="stack compactStack" data-testid="import-changes">
      {changes[0]?.action === "imported" ? null : (
        <li>Imported {formatWhen(run.created_at, timeZone)}. Who did it was not kept then.</li>
      )}
      {changes.map((change) => (
        <li key={change.seq}>
          {ACTIONS[change.action]} {formatWhen(change.at, timeZone)} by {change.actor}
          {change.reason ? `: ${change.reason}` : ""}
        </li>
      ))}
    </ul>
  );
}

export function actionLabel(action) {
  return ACTIONS[action] || action;
}
