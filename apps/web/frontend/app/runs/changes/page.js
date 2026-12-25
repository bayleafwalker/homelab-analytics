import Link from "next/link";

import { AppShell } from "@/components/app-shell";
import { OwnAccountChangeButton, ownAccountError, ownAccountHistory } from "@/components/own-accounts";
import { actionLabel, formatWhen } from "@/components/take-back";
import { getCurrentUser, getImportHistory, getOwnAccounts } from "@/lib/backend";

// What was done with files, newest first. Nothing here is ever removed.
export default async function ImportHistoryPage({ searchParams }) {
  const user = await getCurrentUser();
  const [imports, own] = await Promise.all([getImportHistory(), getOwnAccounts()]);
  const entries = [...imports, ...ownAccountHistory(own.answers)].sort(
    (a, b) => Date.parse(b.at) - Date.parse(a.at) || (b.seq || 0) - (a.seq || 0)
  );
  const canChange = user.role !== "reader";
  const ownError = ownAccountError(searchParams?.own_error);
  return (
    <AppShell
      currentPath="/runs"
      user={user}
      title="History of files"
      eyebrow="Files"
      lede="Every import and every answer about an account, and each time one was taken back or brought back."
    >
      {ownError ? <div className="errorBanner">{ownError}</div> : null}
      <section className="panel section">
        {entries.length === 0 ? (
          <div className="empty">No file has been imported yet.</div>
        ) : (
          <div className="tableWrap">
            <table>
              <thead>
                <tr>
                  <th>When</th>
                  <th>What</th>
                  <th>{own.answers.length ? "File or account" : "File"}</th>
                  <th>Who</th>
                  <th>Change</th>
                </tr>
              </thead>
              <tbody>
                {entries.map((entry) => entry.subject ? (
                  <tr key={`answer-${entry.seq}`}>
                    <td>{formatWhen(entry.at)}</td>
                    <td>{entry.what}</td>
                    <td>{entry.subject}</td>
                    <td>{entry.actor}</td>
                    <td>
                      {canChange && entry.answer ? (
                        <OwnAccountChangeButton answer={entry.answer} back="/runs/changes" />
                      ) : null}
                    </td>
                  </tr>
                ) : (
                  <tr key={`${entry.run_id}-${entry.seq ?? "first"}`}>
                    <td>{formatWhen(entry.at)}</td>
                    <td>
                      {actionLabel(entry.action)}
                      {entry.reason ? `: ${entry.reason}` : ""}
                      {entry.note ? <div className="muted">{entry.note}</div> : null}
                    </td>
                    <td>
                      <Link className="inlineLink" href={`/runs/${entry.run_id}`}>
                        {entry.file_name}
                      </Link>
                    </td>
                    <td>{entry.actor || "not kept then"}</td>
                    <td>
                      {canChange && (entry.can_take_back || entry.can_bring_back) ? (
                        <Link
                          className="inlineLink"
                          href={`/runs/${entry.run_id}/change`}
                          aria-label={`${entry.can_take_back ? "Take back" : "Bring back"} ${entry.file_name}`}
                        >
                          {entry.can_take_back ? "Take back" : "Bring back"}
                        </Link>
                      ) : null}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </AppShell>
  );
}
