import React from "react";

/** A saved, valid upload whose rows have not reached the reports yet. */
export function AwaitingReportsNotice({ run, canRetry }) {
  if (!run?.awaiting_reports) return null;
  if (run.file_unreadable) {
    return (
      <div className="errorBanner" role="status" data-testid="awaiting-reports">
        <p>Not in your reports, and its stored file can&apos;t be read.</p>
      </div>
    );
  }
  return (
    <div className="errorBanner" role="status" data-testid="awaiting-reports">
      <p>Saved, not yet in your reports. Nothing is lost.</p>
      {canRetry ? (
        <form action={`/runs/${run.run_id}/retry`} method="post">
          <button className="primaryButton inlineButton" type="submit">
            Retry import
          </button>
        </form>
      ) : null}
    </div>
  );
}
