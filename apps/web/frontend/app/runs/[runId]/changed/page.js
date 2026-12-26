import Link from "next/link";
import React from "react";

import { ChangePicture } from "@/components/almanac/change";
import { Calendar, CalendarKey } from "@/components/almanac/calendar";
import { AlmanacShell } from "@/components/almanac/shell";
import { ImportChangeButton } from "@/components/take-back";
import { pictureMonth, withFileRows } from "@/lib/almanac/change";
import { textsFor } from "@/lib/almanac/texts";
import {
  getAlmanacMonth,
  getCurrentUser,
  getImportChangePreview,
  getImportHistory,
  getRun
} from "@/lib/backend";

// What a take-back or a bring-back just did.
export default async function ImportChangedPage({ params, searchParams }) {
  const { t, href, asked } = textsFor(searchParams);
  const user = await getCurrentUser();
  const run = await getRun(params.runId);
  const takenBack = run.taken_back;
  const canChange = user.role !== "reader" && (run.can_take_back || run.can_bring_back);
  const [history, today] = await Promise.all([getImportHistory(), getAlmanacMonth()]);
  // The way back, worked out the same way, is what it was before.
  const reverse = canChange
    ? (await getImportChangePreview(params.runId, takenBack ? "bring-back" : "take-back")).preview
    : null;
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

  const changed = (reverse?.months || []).map((row) => ({
        month: row.month,
        currency: row.currency,
        now: row.known_before ? [row.income_before, row.expense_before] : null,
    was: row.known_after ? [row.income_after, row.expense_after] : null
  }));
  const others = changed.filter((row) => row.month !== month).reverse();
  const say = (row) => {
    const money = (value) => t.money(value, row.currency);
    return (
      <p key={`${row.month}-${row.currency}`}>
        {row.now
          ? t.monthIs(t.monthYear(row.month), money(row.now[0]), money(row.now[1]))
          : t.monthUnknown(t.monthYear(row.month))}
        {row.was ? ` ${t.monthWas(money(row.was[0]), money(row.was[1]))}` : ""}
      </p>
    );
  };
  const picture =
    view && !takenBack && reverse?.days?.length ? withFileRows(view, reverse.days, currency, false) : null;

  return (
    <AlmanacShell user={user} t={t} href={href} current="history">
      <div>
        <h1>{takenBack ? t.takenBackTitle : t.broughtBackTitle}</h1>
      </div>
      <div className="sheet">
        {read.failed ? <p>{read.failed === "updating" ? t.updating : t.unread}</p> : null}
        <div className={`two${view?.accounts.length ? "" : " one"}`}>
          {picture ? (
            <ChangePicture t={t} view={picture.view} currency={currency} parts={picture.parts} fresh />
          ) : view?.accounts.length ? (
            <figure>
              <Calendar t={t} view={view} currency={currency} />
              <CalendarKey t={t} view={view} currency={currency} />
            </figure>
          ) : null}
          <div className="slip" role="status">
            <p>
              <b>{takenBack ? t.noLonger(run.file_name) : t.again(run.file_name)}</b>
            </p>
            {searchParams?.later ? (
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
            {gone.length ? <p>{t.left(gone)}</p> : null}
            {joined.length ? <p>{t.joins(joined)}</p> : null}
            {takenBack && !run.file_unreadable ? <p>{t.keptInHistory}</p> : null}
            <div className="row acts">
              <Link className="button primary" href={href(month === thisMonth ? "/" : `/?month=${month}`)}>
                {t.see(month)}
              </Link>
              {canChange && !(takenBack && run.file_unreadable) ? (
                <ImportChangeButton
                  runId={run.run_id}
                  action={takenBack ? "bring-back" : "take-back"}
                  label={takenBack ? t.bringBack : t.takeBack}
                  lang={asked}
                />
              ) : null}
              <Link className="button" href={href("/runs/changes")}>
                {t.toHistory}
              </Link>
            </div>
          </div>
        </div>
      </div>
    </AlmanacShell>
  );
}
