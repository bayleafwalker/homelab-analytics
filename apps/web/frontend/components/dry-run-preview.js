import React from "react";

function formatIssueLocation(issue) {
  const parts = [];
  if (issue?.column) {
    parts.push(`column ${issue.column}`);
  }
  if (issue?.row_number) {
    parts.push(`row ${issue.row_number}`);
  }
  return parts.join(" / ");
}

function formatDateRangeLabel(dateRange) {
  if (!dateRange?.start || !dateRange?.end) {
    return "n/a";
  }
  const column = dateRange?.column ? ` (${dateRange.column})` : "";
  return `${dateRange.start} to ${dateRange.end}${column}`;
}

// What a no-landing dry run found. `children` is the caller's decision step.
export function DryRunPreview({ preview, children }) {
  const issues = Array.isArray(preview?.issues) ? preview.issues : [];
  return (
    <div className="stack compactStack uploadWizardPreview">
      <div className="metricLabel">Dry-run preview</div>
      <div className="metaGrid uploadWizardMeta">
        <div className="metaItem">
          <div className="metricLabel">Target</div>
          <div>{preview?.target?.title || "n/a"}</div>
        </div>
        <div className="metaItem">
          <div className="metricLabel">Row count</div>
          <div>{Number(preview?.row_count || 0)}</div>
        </div>
        <div className="metaItem">
          <div className="metricLabel">Date range</div>
          <div>{formatDateRangeLabel(preview?.date_range)}</div>
        </div>
        <div className="metaItem">
          <div className="metricLabel">Detected issues</div>
          <div className={issues.length > 0 ? "warnText" : "muted"}>
            {issues.length}
          </div>
        </div>
      </div>
      {issues.length > 0 ? (
        <div className="stack compactStack uploadWizardIssueList">
          <div className="metricLabel">Dry-run issues</div>
          <div className="entityList">
            {issues.map((issue, index) => (
              <article className="entityCard" key={`${issue.code || "issue"}-${index}`}>
                <div className="entityHeader">
                  <div>
                    <div className="metricLabel">{issue.code || "validation_issue"}</div>
                    <h3>{issue.message || "Validation issue detected."}</h3>
                  </div>
                  {formatIssueLocation(issue) ? (
                    <span className="statusPill status-rejected">
                      {formatIssueLocation(issue)}
                    </span>
                  ) : null}
                </div>
              </article>
            ))}
          </div>
        </div>
      ) : null}
      {preview?.take_back_notice ? (
        <div className="warnText" data-testid="take-back-notice">
          {preview.take_back_notice}
        </div>
      ) : null}
      {children}
    </div>
  );
}
