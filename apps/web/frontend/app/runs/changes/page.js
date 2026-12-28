import Link from "next/link";
import React from "react";

import { AlmanacShell } from "@/components/almanac/shell";
import { textsFor } from "@/lib/almanac/texts";
import { getCurrentUser, getImportHistory, getOwnAccounts } from "@/lib/backend";
import { roleOf } from "@/lib/role";

/** The day and short month of a moment on the household clock. */
function datePart(t, iso, timeZone) {
  const day = new Intl.DateTimeFormat("sv-SE", { timeZone }).format(new Date(iso));
  return { day: Number(day.slice(8)), month: t.monthShort(day.slice(0, 7)) };
}

function Line({ t, at, zone, struck, title, children }) {
  const { day, month } = datePart(t, at, zone);
  return (
    <li className={`h${struck ? " gone" : ""}`}>
      <div className="dnum" aria-hidden="true">
        {day}
        <small>{month}</small>
      </div>
      <div className="stack compactStack">
        <div className="line">
          <h2 className="ht">{title}</h2>
          <span className="muted">{t.when(at, zone)}</span>
        </div>
        {children}
      </div>
    </li>
  );
}

function FileLine({ t, href, entry, zone, struck, canChange }) {
  const run = `/runs/${entry.run_id}`;
  const offer = canChange && (entry.can_take_back || entry.can_bring_back);
  return (
    <Line t={t} at={entry.at} zone={zone} struck={struck} title={`${t.action[entry.action]}: ${entry.file_name}`}>
      {entry.accounts?.length ? <p>{t.account(entry.accounts)}</p> : null}
      {entry.reason ? <p>{entry.reason}</p> : null}
      {entry.note ? <p lang="en">{entry.note}</p> : null}
      {struck ? (
        <p>
          <b>{t.isTakenBack}</b>
        </p>
      ) : null}
      <p className="muted">{entry.actor ? t.by(entry.actor) : t.byUnknown}</p>
      <div className="buttonRow">
        {offer ? (
          <Link
            className="ghostButton"
            href={href(`${run}/change`)}
            prefetch={false}
            aria-label={`${entry.can_take_back ? t.takeBack : t.bringBack} ${entry.file_name}`}
          >
            {entry.can_take_back ? t.takeBackThe : t.bringBackThe}
          </Link>
        ) : null}
        <Link className="inlineLink" href={run} prefetch={false}>
          {t.details}
          <span className="srOnly"> {entry.file_name}</span>
        </Link>
      </div>
    </Line>
  );
}

// An answer about an account: its own route takes it back and brings it back.
function AnswerLine({ t, asked, answer, change, newest, zone, canChange }) {
  const own = change.own ?? answer.own;
  const action = answer.taken_back ? "bring-back" : "take-back";
  return (
    <Line
      t={t}
      at={change.at}
      zone={zone}
      struck={answer.taken_back && change.action !== "taken_back"}
      title={`${t.answer[change.action]}: ${t.aboutEnding(answer.ends, answer.payee)}`}
    >
      <p>{t.answerIs(own, change.account_id || answer.account_id)}</p>
      {answer.taken_back && change.action !== "taken_back" ? (
        <p>
          <b>{t.isTakenBack}</b>
        </p>
      ) : null}
      <p className="muted">{t.by(change.actor)}</p>
      {canChange && newest ? (
        <form action={`/review/own-account/${answer.answer_id}/${action}`} method="post">
          <input type="hidden" name="back" value="/runs/changes" />
          {asked ? <input type="hidden" name="lang" value={asked} /> : null}
          <input type="hidden" name="request_id" value={crypto.randomUUID()} />
          <button className="ghostButton" type="submit" aria-label={`${answer.taken_back ? t.bringBack : t.takeBack} ${t.aboutEnding(answer.ends, answer.payee)}`}>
            {answer.taken_back ? t.bringBack : t.takeBack}
          </button>
        </form>
      ) : null}
    </Line>
  );
}

// Everything that changed what is known, newest first. Nothing here is ever removed.
export default async function HistoryPage(props) {
  const searchParams = await props.searchParams;
  const { t, href, asked } = textsFor(searchParams);
  const user = await getCurrentUser();
  const [{ entries: imports, timezone, total }, own] = await Promise.all([getImportHistory(), getOwnAccounts()]);
  const canChange = roleOf(user) !== "reader";
  // Newest first, so the first line of a file says whether it counts now.
  const takenBack = new Set();
  const seen = new Set();
  for (const entry of imports) {
    if (!seen.has(entry.run_id) && entry.action === "taken_back") takenBack.add(entry.run_id);
    seen.add(entry.run_id);
  }
  const lines = [
    ...imports.map((entry) => ({ at: entry.at, seq: entry.seq, entry })),
    ...own.answers.flatMap((answer) =>
      answer.changes.map((change, number) => ({
        at: change.at,
        seq: change.seq,
        answer,
        change,
        newest: number === answer.changes.length - 1
      }))
    )
  ].sort((a, b) => Date.parse(b.at) - Date.parse(a.at) || (b.seq || 0) - (a.seq || 0));
  const error = searchParams?.own_error;

  return (
    <AlmanacShell user={user} t={t} href={href} currentPath="/runs/changes" title={t.historyTitle} eyebrow={t.shell?.sections.Data || "Data"} lede={t.historyLead}>
      <>
        {own.failed ? (
          <p className="errorBanner" role="alert">
            {t.answersUnread}
          </p>
        ) : null}
        {error ? (
          <p className="errorBanner" role="alert">
            {t.ownError[error] || t.ownError.failed}
          </p>
        ) : null}
      </>
      <article className="panel section">
        {lines.length ? (
          <ul className="list hist">
            {lines.map((line) =>
              line.entry ? (
                <FileLine
                  key={`${line.entry.run_id}-${line.seq ?? "first"}`}
                  t={t}
                  href={href}
                  entry={line.entry}
                  zone={timezone}
                  struck={line.entry.action !== "taken_back" && takenBack.has(line.entry.run_id)}
                  canChange={canChange}
                />
              ) : (
                <AnswerLine key={`answer-${line.seq}`} t={t} asked={asked} zone={timezone} canChange={canChange} {...line} />
              )
            )}
          </ul>
        ) : own.failed ? null : (
          <>
            <h2>{t.historyEmpty}</h2>
            <p>{t.historyEmptyLead}</p>
          </>
        )}
        {total > imports.length ? (
          <p className="muted">{t.newestOf(imports.length, total)}</p>
        ) : null}
        <p>
          <Link className="inlineLink" href="/runs" prefetch={false}>
            {t.allRuns}
          </Link>
        </p>
      </article>
    </AlmanacShell>
  );
}
