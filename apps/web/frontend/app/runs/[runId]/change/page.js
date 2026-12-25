import Link from "next/link";
import { redirect } from "next/navigation";

import { AppShell } from "@/components/app-shell";
import { ImportChangeButton, WaysToPutFilesBack } from "@/components/take-back";
import { formatMoney } from "@/lib/format";
import { getCurrentUser, getImportChangePreview, getRun } from "@/lib/backend";

function monthName(month) {
  return new Date(`${month}-01T00:00:00Z`).toLocaleString("en-GB", {
    month: "long",
    year: "numeric",
    timeZone: "UTC"
  });
}

// What taking an older import back, or bringing it back, does to the figures.
export default async function ImportChangePage({ params }) {
  const user = await getCurrentUser();
  const run = await getRun(params.runId);
  if (user.role === "reader" || !(run.can_take_back || run.can_bring_back)) {
    redirect(`/runs/${params.runId}`);
  }
  const takeBack = run.can_take_back;
  const { preview, refusal } = await getImportChangePreview(
    params.runId,
    takeBack ? "take-back" : "bring-back"
  );
  const verb = takeBack ? "Take back" : "Bring back";
  return (
    <AppShell
      currentPath="/runs"
      user={user}
      title={`${verb} ${run.file_name}?`}
      eyebrow="Files"
      lede={
        takeBack
          ? run.file_unreadable
            ? "Its stored file can't be read, so this can't be undone unless the file is put back."
            : "The file is kept, and you can bring it back."
          : refusal
            ? "It can't be brought back now."
            : "Its rows count again, and you can take it back again."
      }
    >
      <section className="panel section stack">
        {refusal ? <div className="errorBanner">{refusal}</div> : null}
        {run.file_unreadable ? (
          <>
            <p>{takeBack ? "Try these first:" : "Put the file back, then try again:"}</p>
            <WaysToPutFilesBack />
          </>
        ) : null}
        {preview ? (
          <>
            <p>
              {preview.rows_changed} {takeBack ? "rows go away." : "rows come back."}
              {preview.rows_unchanged
                ? ` ${preview.rows_unchanged} rows stay, because another file has them too.`
                : ""}
            </p>
            {preview.months.length ? (
              <div className="tableWrap">
                <table>
                  <thead>
                    <tr>
                      <th>Month</th>
                      <th>Money in</th>
                      <th>Money out</th>
                    </tr>
                  </thead>
                  <tbody>
                    {preview.months.map((row) => (
                      <tr key={`${row.month}-${row.currency}`}>
                        <td>{monthName(row.month)}</td>
                        <td>
                          {formatMoney(row.income_before, row.currency)} →{" "}
                          {formatMoney(row.income_after, row.currency)}
                        </td>
                        <td>
                          {formatMoney(row.expense_before, row.currency)} →{" "}
                          {formatMoney(row.expense_after, row.currency)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <p>No month changes.</p>
            )}
          </>
        ) : null}
        <div className="buttonRow">
          {preview ? (
            <ImportChangeButton
              runId={run.run_id}
              action={takeBack ? "take-back" : "bring-back"}
              label={verb}
              primary
            />
          ) : null}
          <Link className="ghostButton" href="/runs/changes">
            Cancel
          </Link>
        </div>
      </section>
    </AppShell>
  );
}
