import Link from "next/link";
import { redirect } from "next/navigation";
import React from "react";

import { AppShell } from "@/components/app-shell";
import { OverlapQuestions } from "@/components/overlap-questions";
import { ResponsiveTable } from "@/components/responsive-table";
import { BlockedByNotice, WaysToPutFilesBack } from "@/components/take-back";
import { getBlockingRun, getCurrentUser, getOverlap } from "@/lib/backend";
import { formatDay, formatMoney } from "@/lib/format";
import { overlapError } from "@/lib/overlap-answers";

const LEDES = {
  waiting: "Nothing of this file is imported yet. Look at what it shares with the others first.",
  taken_back: "This file is taken back. Look at what it shares with the others before it counts again.",
  counts: "This file counts. A booking that is in another file too counts once."
};

const DONE = {
  saved: "Saved.",
  "taken-back": "Taken back. Both bookings count until you decide again."
};

function describe(row) {
  return `${formatDay(row.booked_at)}, ${row.payee}`;
}

function Answers({ runId, overlap }) {
  const rows = [
    ...overlap.pairs
      .filter((pair) => pair.why === "answered")
      .map(({ row, partner }) => ({ row, said: `The same as ${describe(partner)}` })),
    ...overlap.apart.map(({ row, others }) => ({
      row,
      said: `Not the same as ${others.map(describe).join(" or ")}`
    }))
  ];
  if (!rows.length) return null;
  return (
    <article className="panel section stack" data-testid="overlap-answers">
      <div className="sectionHeader">
        <div>
          <div className="eyebrow">Your answers</div>
          <h2>What you decided</h2>
        </div>
      </div>
      <ResponsiveTable
        label="Your answers"
        rows={rows}
        rowKey={({ row }) => row.key}
        columns={[
          { key: "row", header: "Booking", primary: true, cell: ({ row }) => describe(row) },
          { key: "said", header: "Answer" },
          {
            key: "amount",
            header: "Amount",
            align: "end",
            cell: ({ row }) => formatMoney(row.amount, row.currency)
          },
          {
            key: "change",
            header: "Change",
            hideLabel: true,
            cell: ({ row }) => (
              <form action={`/runs/${runId}/overlap/answer`} method="post">
                <input type="hidden" name="take_back" value={row.key} />
                <input type="hidden" name="request_id" value={crypto.randomUUID()} />
                <button
                  className="ghostButton"
                  type="submit"
                  aria-label={`Take back the answer about ${describe(row)}`}
                >
                  Take back
                </button>
              </form>
            )
          }
        ]}
      />
    </article>
  );
}

function Refused({ refusal, reason, blockedBy }) {
  return (
    <>
      <div className="errorBanner">{refusal}</div>
      {reason === "unreadable" && !blockedBy ? <WaysToPutFilesBack /> : null}
      <BlockedByNotice blockedBy={blockedBy} reason={reason} canChange />
    </>
  );
}

// What a file shares with the others that count, and the person's answers.
export default async function OverlapPage(props) {
  const searchParams = await props.searchParams;
  const { runId } = await props.params;
  const user = await getCurrentUser();
  if (user.role === "reader") redirect(`/runs/${runId}`);
  const { overlap, refusal, blockedByRunId, blockedReason } = await getOverlap(runId);
  if (overlap?.state === "imported") {
    const said = searchParams?.error === "imported";
    redirect(said ? `/runs/${overlap.imported_as}/overlap?error=imported` : `/ingest-summary/${overlap.imported_as}`);
  }
  const blockedBy = await getBlockingRun(blockedByRunId);
  const error = overlapError(searchParams?.error);
  const done = DONE[searchParams?.done];
  const near = (overlap?.pairs || []).filter((pair) =>
    ["near_day", "same_day_near_end"].includes(pair.why)
  );
  const questions = overlap?.questions || [];
  const waiting = overlap?.state === "waiting";
  const canSend = overlap && (overlap.state !== "counts" || questions.length || near.length);

  return (
    <AppShell
      currentPath="/runs"
      user={user}
      title={overlap ? `Shared bookings in ${overlap.file_name}` : "Shared bookings"}
      eyebrow="Import"
      lede={overlap ? LEDES[overlap.state] : ""}
    >
      <section className="stack">
        {error ? <div className="errorBanner">{error}</div> : null}
        {done ? (
          <div className="successBanner" role="status">
            {done} {searchParams?.later ? "The figures will follow in a moment." : ""}
          </div>
        ) : null}
        {overlap ? null : <Refused refusal={refusal} reason={blockedReason} blockedBy={blockedBy} />}
        {overlap ? (
          <article className="panel section stack" data-testid="overlap-summary">
            <div className="metaGrid overlapSummary">
              <div className="metaItem">
                <div className="metricLabel">Already in another file</div>
                <div>{overlap.already}</div>
              </div>
              <div className="metaItem">
                <div className="metricLabel">{waiting ? "New" : "Only in this file"}</div>
                <div>{overlap.new}</div>
              </div>
              <div className="metaItem">
                <div className="metricLabel">To decide</div>
                <div>{questions.length}</div>
              </div>
            </div>
            <p className="muted">
              {overlap.state === "counts" && questions.length
                ? "Until you decide, both bookings of each question count, so sums may be too high. "
                : ""}
              Each booking counts once, with the bank&apos;s own row where there is one. You can take
              back the file and every answer afterwards.
              {waiting ? " If you go away now, the file waits, and the front page says so." : ""}
            </p>
          </article>
        ) : null}
        {canSend ? (
          <OverlapQuestions
            runId={runId}
            state={overlap.state}
            questions={questions}
            repeated={overlap.repeated || []}
            near={near}
            requestId={crypto.randomUUID()}
          >
            {waiting ? (
              <button className="ghostButton" type="submit" name="leave_out" value="1" formNoValidate>
                Leave it: import nothing
              </button>
            ) : (
              <Link className="ghostButton" href={`/runs/${runId}`}>
                Leave as it is
              </Link>
            )}
          </OverlapQuestions>
        ) : (
          <div className="buttonRow">
            <Link className="ghostButton" href={`/runs/${runId}`}>
              Back to the import
            </Link>
          </div>
        )}
        {overlap ? <Answers runId={runId} overlap={overlap} /> : null}
      </section>
    </AppShell>
  );
}
