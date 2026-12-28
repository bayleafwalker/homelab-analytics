import Link from "next/link";
import { redirect } from "next/navigation";
import React from "react";

import { ChangePicture } from "@/components/almanac/change";
import { Calendar, CalendarKey } from "@/components/almanac/calendar";
import { ToLookAt } from "@/components/almanac/to-look-at";
import { AlmanacShell } from "@/components/almanac/shell";
import { ImportChangeButton, isAccountFile } from "@/components/take-back";
import { headlineFigure, monthSide, pictureMonth, withFileRows } from "@/lib/almanac/change";
import { textsFor } from "@/lib/almanac/texts";
import {
  getAlmanacMonth,
  getCurrentUser,
  getImportChangePreview,
  getImportHistory,
  getOpenOverlaps,
  getRun
} from "@/lib/backend";
import { roleOf } from "@/lib/role";

// What a take-back or a bring-back just did.
export default async function ImportChangedPage(props) {
  const searchParams = await props.searchParams;
  const params = await props.params;
  const { t, href, asked } = textsFor(searchParams);
  const user = await getCurrentUser();
  const run = await getRun(params.runId);
  if (!run.taken_back && !(run.changes || []).some((change) => change.action !== "imported")) {
    redirect(`/runs/${params.runId}`);
  }
  const takenBack = run.taken_back;
  const canChange = roleOf(user) !== "reader" && (run.can_take_back || run.can_bring_back);
  // The way back, worked out the same way, is what it was before. Asking for it
  // also brings the figures up to date, so the calendar is read after it.
  const reverse = canChange
    ? (await getImportChangePreview(params.runId, takenBack ? "bring-back" : "take-back")).preview
    : null;
  const shared = { t, href, asked, user, run, canChange };
  const later = Boolean(searchParams?.later) && !reverse;
  if (!isAccountFile(run)) return <KeptFileResult {...shared} reverse={reverse} later={later} />;
  return accountFileResult({ ...shared, reverse, later });
}

function Result({ t, href, user, run, children, picture }) {
  return (
    <AlmanacShell
      user={user}
      t={t}
      href={href}
      currentPath="/runs/changes"
      title={run.taken_back ? t.takenBackTitle : t.broughtBackTitle}
      eyebrow={t.historyTitle}
    >
      <article className="panel section">
        <div className={picture ? "almanacColumns" : undefined}>
          {picture}
          <div className="stack compactStack" role="status">
            <p>
              <b>{run.taken_back ? t.noLonger(run.file_name) : t.again(run.file_name)}</b>
            </p>
            {children}
          </div>
        </div>
      </article>
    </AlmanacShell>
  );
}

function Actions({ t, href, asked, run, canChange, children }) {
  const takenBack = run.taken_back;
  return (
    <div className="buttonRow">
      {children}
      {canChange && !(takenBack && run.file_unreadable) ? (
        <ImportChangeButton
          runId={run.run_id}
          action={takenBack ? "bring-back" : "take-back"}
          label={takenBack ? t.bringBack : t.takeBack}
          lang={asked}
        />
      ) : null}
      <Link className="ghostButton" href={href("/runs/changes")}>
        {t.toHistory}
      </Link>
    </div>
  );
}

// A loan, budget, subscription or price file: its own figures, and no calendar.
function KeptFileResult({ reverse, later, ...shared }) {
  const { t, run } = shared;
  const figure = (value, currency) => headlineFigure(t, value, currency) ?? t.notKnown;
  return (
    <Result {...shared}>
      {later ? <p>{t.follows}</p> : null}
      {reverse?.headline?.map((line) => (
        <p key={`${line.label}-${line.currency}`}>
          {t.changedLine(t.headline(line.label), figure(line.before, line.currency), figure(line.after, line.currency))}
        </p>
      ))}
      {reverse && !reverse.headline?.length ? <p>{t.nothingChanges}</p> : null}
      {run.taken_back && !run.file_unreadable ? <p>{t.keptInHistory}</p> : null}
      <Actions {...shared} />
    </Result>
  );
}

async function accountFileResult({ reverse, later, ...shared }) {
  const { t, href, run } = shared;
  const takenBack = run.taken_back;
  const [history, today, overlaps] = await Promise.all([
    getImportHistory(),
    getAlmanacMonth(),
    getOpenOverlaps()
  ]);
  const thisMonth = today.view?.today.slice(0, 7);
  const month = pictureMonth(reverse?.days || [], thisMonth || reverse?.months?.at(-1)?.month);
  const read = !today.view || month === today.view.month ? today : await getAlmanacMonth(month);
  const view = read.view;
  const currency =
    reverse?.days?.find((day) => day.date.startsWith(month))?.currency ||
    (view?.currencies.includes("EUR") ? "EUR" : view?.currencies[0]);

  // Accounts that left the calendar with this change, or came back to it.
  const listed = history.entries.find((entry) => entry.run_id === run.run_id)?.accounts || [];
  const shown = view && new Set(view.accounts.map((account) => account.name.toLowerCase()));
  const unseen = shown ? listed.filter((name) => !shown.has(name.toLowerCase())) : [];
  const gone = takenBack ? (reverse?.accounts_added ?? unseen) : [];
  const joined = takenBack ? [] : reverse?.accounts_gone || [];

  // The reverse preview's "before" is now, and its "after" is how it was.
  const sides = (row, side) => [monthSide(row, "income", side), monthSide(row, "expense", side)];
  const say = (row) => {
    const money = (value) => (value === null ? t.notKnown : t.money(value, row.currency));
    const now = sides(row, "before");
    const was = sides(row, "after");
    return (
      <p key={`${row.month}-${row.currency}`}>
        {now.some((value) => value !== null)
          ? t.monthIs(t.monthYear(row.month), ...now.map(money))
          : t.monthUnknown(t.monthYear(row.month))}
        {was.some((value) => value !== null) ? ` ${t.monthWas(...was.map(money))}` : ""}
      </p>
    );
  };
  const changed = reverse?.months || [];
  const others = changed.filter((row) => row.month !== month).reverse();
  const added = view && !takenBack && reverse?.days?.length ? withFileRows(view, reverse.days, currency, false) : null;
  const picture =
    added && view.accounts.length ? (
      <ChangePicture t={t} view={added.view} currency={currency} parts={added.parts} fresh />
    ) : view?.accounts.length ? (
      <figure>
        <Calendar t={t} view={view} currency={currency} />
        <CalendarKey t={t} view={view} currency={currency} />
      </figure>
    ) : null;

  return (
    <Result {...shared} picture={picture}>
      {read.failed ? <p>{read.failed === "updating" ? t.updating : t.unread}</p> : null}
      {later && !view ? (
        <p>{t.follows}</p>
      ) : (
        <>
          {changed.filter((row) => row.month === month).map(say)}
          {others.length ? (
            <details>
              <summary>{t.otherMonths(new Set(others.map((row) => row.month)).size)}</summary>
              {others.map(say)}
            </details>
          ) : null}
        </>
      )}
      <ToLookAt t={t} recounts={[]} overlaps={overlaps} />
      {gone.length ? <p>{t.left(gone)}</p> : null}
      {joined.length ? <p>{t.joins(joined)}</p> : null}
      {takenBack && !run.file_unreadable ? <p>{t.keptInHistory}</p> : null}
      <Actions {...shared}>
        <Link className="primaryButton" href={href(!month || month === thisMonth ? "/" : `/?month=${month}`)}>
          {month ? t.see(month) : t.seeNow}
        </Link>
      </Actions>
    </Result>
  );
}
