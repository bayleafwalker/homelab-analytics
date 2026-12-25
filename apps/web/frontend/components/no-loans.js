import React from "react";

// The API has no debt ratio when no loan file is imported. Silence, or 0%,
// would read as "no debt".
export function missingDebtRatio(rows) {
  return rows.length > 0 && !rows.some((row) => row.ratio_name === "debt_service_ratio");
}

export function NoLoansCard() {
  return (
    <article className="panel metricCard">
      <div className="metricLabel">Debt service ratio</div>
      <div className="muted">
        No loans are imported, so this is not known.{" "}
        <a className="inlineLink" href="/upload">
          Upload a loan file
        </a>
      </div>
    </article>
  );
}
