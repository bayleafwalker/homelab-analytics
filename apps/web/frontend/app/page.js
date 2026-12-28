import Link from "next/link";
import { redirect } from "next/navigation";
import React from "react";

import { Calendar, CalendarKey } from "@/components/almanac/calendar";
import { DayKeys } from "@/components/almanac/day-keys";
import { DayPanel } from "@/components/almanac/day-panel";
import { Months } from "@/components/almanac/months";
import { Questions } from "@/components/almanac/questions";
import { ToLookAt } from "@/components/almanac/to-look-at";
import { AlmanacShell } from "@/components/almanac/shell";
import { ForgetDrafts } from "@/components/forget-drafts";
import { StatePanel } from "@/components/state-panel";
import { knownBetween, lastOfMonth, shiftMonth } from "@/lib/almanac/model";
import { textsFor } from "@/lib/almanac/texts";
import {
  getAlmanacDay,
  getAlmanacMonth,
  getCurrentUser,
  getImportHistory,
  getOpenOverlaps,
  getOwnAccounts,
  getRecounts
} from "@/lib/backend";
import { hasRequiredRole } from "@/lib/nav-model";

const MONTH_RE = /^\d{4}-(0[1-9]|1[0-2])$/;

/** The month asked for, never past today. */
async function monthView(asked) {
  const read = await getAlmanacMonth(MONTH_RE.test(asked || "") ? asked : undefined);
  return read.view?.month > read.view?.today.slice(0, 7) ? getAlmanacMonth() : read;
}

function accountLine(t, account, view) {
  const first = `${view.month}-01`;
  const last = lastOfMonth(view.month);
  const until = view.today < last ? view.today : last;
  const known = knownBetween(account.periods, first, until);
  if (known.endsOnRow) return t.accountTo(account.name, t.dayShort(until), true);
  if (known.state === "whole") {
    return until === last ? t.accountWhole(account.name) : t.accountToToday(account.name);
  }
  if (known.state === "none") {
    return t.accountNone(account.name, view.month, known.to && t.dayShort(known.to), known.rows);
  }
  return known.parts
    .map(({ from, to, rows }) => {
      if (from && to) return t.accountBetween(account.name, t.dayShort(from), t.dayShort(to), rows);
      if (to) return t.accountTo(account.name, t.dayShort(to), rows);
      return t.accountFrom(account.name, t.dayShort(from));
    })
    .join(" ");
}

function Versus({ t, view, currency }) {
  const found = view.comparison[currency];
  if (!found) return null;
  const to = t.dayShort(found.to);
  const before = t.dayShort(found.previous_to);
  const now = t.money(found.out, currency);
  const then = t.money(found.previous_out, currency);
  return (
    <p>
      {found.all_accounts
        ? t.versusAll(to, now, before, then, found.to < view.today && found.to < lastOfMonth(view.month))
        : t.versusSome(found.accounts, to, now, before, then)}
    </p>
  );
}

/** Which month, and today with it. */
function titlesOf(t, view) {
  const current = view.month === view.today.slice(0, 7);
  const today = view.days.find((day) => day.date === view.today);
  return {
    title: current ? t.soFar(view.month) : t.monthYear(view.month),
    eyebrow: current
      ? [t.dayLong(view.today), today?.holiday && t.holidayName(today.holiday)].filter(Boolean).join(", ")
      : t.calendarTitle
  };
}

function Heading({ t, view, currency }) {
  const totals = view.totals[currency];
  const known = totals && totals.in !== null;
  const partial = known && totals.accounts_whole < totals.accounts_total;
  const lines = totals?.complete ? (
    <p>{t.allWhole}</p>
  ) : (
    view.accounts.map((account) => <p key={account.name}>{accountLine(t, account, view)}</p>)
  );
  // A phone has room for one sentence: the comparison, when there is one.
  const compare = view.comparison[currency];
  const versus = <Versus t={t} view={view} currency={currency} />;
  const net = known ? (
    <>
      {t.net(t.money(Math.abs(totals.net), currency), Math.sign(Number(totals.net)), partial)}
      {totals.moves ? <span className="wide"> {t.movesOut}</span> : null}
    </>
  ) : null;
  return (
    <section className="hero almanacHero">
      <article className="panel heroCard">
        {known ? (
          <>
            <p className="almanacSum">
              <span>
                <b>{t.money(totals.in, currency)}</b> {t.moneyIn},
              </span>{" "}
              <span>
                <b>{t.money(totals.out, currency)}</b> {t.moneyOut}
              </span>
            </p>
            <p className={compare ? "wide" : undefined}>{net}</p>
          </>
        ) : (
          <p className="almanacSum">{t.nothingKnownMonth}</p>
        )}
        {versus}
      </article>
      <article className="panel heroCard">
        {/* Wide screens read it beside the figures; a phone opens it. */}
        <div className="wide">
          <h2 className="metricLabel">{t.aboutAccounts}</h2>
          {lines}
        </div>
        <details className="narrow">
          <summary>{totals && totals.accounts_whole < totals.accounts_total ? t.notAllKnown(view.month) : t.aboutAccounts}</summary>
          {compare && net ? <p>{net}</p> : null}
          {lines}
        </details>
      </article>
    </section>
  );
}

export default async function NowPage(props) {
  const searchParams = await props.searchParams;
  // Links from before the front page moved.
  if (searchParams?.asof) redirect(`/overview?asof=${encodeURIComponent(searchParams.asof)}`);
  const { t, href } = textsFor(searchParams);
  const user = await getCurrentUser();
  const [read, own, overlaps, recounts] = await Promise.all([
    monthView(searchParams?.month),
    getOwnAccounts(),
    getOpenOverlaps(),
    getRecounts()
  ]);
  const shell = { user, t, href, currentPath: "/" };
  const unread = (failed) => (
    <AlmanacShell {...shell} title={t.calendarTitle} eyebrow={t.shell?.sections.Today || "Today"}>
      <StatePanel tone={failed === "updating" ? "loading" : "error"} title={failed === "updating" ? t.updating : t.unread} />
    </AlmanacShell>
  );
  if (read.failed) return unread(read.failed);
  const { view } = read;
  const thisMonth = view.today.slice(0, 7);
  const current = view.month === thisMonth;

  if (!view.accounts.length) {
    const canBring = hasRequiredRole(user, "operator");
    // Never having had a bank file is not the same as having none that counts.
    const past = await getImportHistory().catch(() => null);
    if (!past) return unread("failed");
    const had = past.entries.some(
      (entry) => entry.dataset_name === "account_transactions" || entry.accounts?.length
    );
    return (
      <AlmanacShell {...shell} {...titlesOf(t, view)} title={had ? t.noneCountsTitle : t.emptyTitle}>
        <StatePanel
          title={had ? t.noneCountsLead : canBring ? t.emptyLead : t.emptyReader}
          action={canBring ? { href: "/upload", label: t.bringFile } : undefined}
          secondaryAction={had ? { href: href("/runs/changes"), label: t.seeHistory } : undefined}
        />
        <section className="almanacColumns">
          <article className="panel section">
            <Calendar t={t} view={view} />
            <CalendarKey t={t} view={view} />
          </article>
          <Questions t={t} questions={own.questions} failed={own.failed} canAnswer={hasRequiredRole(user, "operator")} />
        </section>
      </AlmanacShell>
    );
  }

  const currency =
    [searchParams?.currency, "EUR"].find((code) => view.currencies.includes(code)) || view.currencies[0];
  const several = view.currencies.length > 1;
  const address = (params) => {
    const query = new URLSearchParams(
      Object.entries({ ...params, currency: several ? params.currency || currency : undefined }).filter(([, v]) => v)
    );
    return href(query.size ? `/?${query}` : "/");
  };
  const withMoney = view.days.filter((day) => day.date <= view.today && day.figures[currency]);
  const wanted = `${view.month}-${String(searchParams?.day || "").padStart(2, "0")}`;
  const chosen = view.days.some((day) => day.date === wanted)
    ? wanted
    : withMoney.at(-1)?.date || (current ? view.today : `${view.month}-01`);
  const { day, failed } = await getAlmanacDay(chosen);
  if (failed) return unread(failed);
  const firstMonth = view.accounts
    .flatMap((account) => account.periods.map((period) => period.from.slice(0, 7)))
    .sort()[0];
  const earlier = shiftMonth(view.month, -1);
  const later = shiftMonth(view.month, 1);

  return (
    <AlmanacShell {...shell} {...titlesOf(t, view)}>
      <ForgetDrafts overlaps={overlaps} />
      <ToLookAt t={t} recounts={recounts} overlaps={overlaps} />
      <Heading t={t} view={view} currency={currency} />
      <section className="almanacColumns almanacCalendar">
        <article className="panel section">
          <div className="almanacBar">
            {view.month > firstMonth ? (
              <Link className="ghostButton" href={address({ month: earlier })} prefetch={false}>
                <span aria-hidden="true">‹ </span>
                <span className="srOnly">{t.previousMonth}: </span>
                {t.month(earlier)}
              </Link>
            ) : null}
            {view.month < thisMonth ? (
              <Link className="ghostButton" href={address({ month: later === thisMonth ? undefined : later })} prefetch={false}>
                <span className="srOnly">{t.nextMonth}: </span>
                {t.month(later)}
                <span aria-hidden="true"> ›</span>
              </Link>
            ) : null}
            {several ? (
              <>
                <span className="muted">{t.inCurrency(currency)}</span>
                {view.currencies
                  .filter((code) => code !== currency)
                  .map((code) => (
                    <Link
                      key={code}
                      className="ghostButton"
                      href={address({ month: searchParams?.month && view.month, currency: code })}
                    >
                      {t.otherCurrency(code)}
                    </Link>
                  ))}
              </>
            ) : null}
          </div>
          <Calendar
            t={t}
            view={view}
            currency={currency}
            chosen={chosen}
            hrefFor={(date) => address({ month: view.month, day: String(Number(date.slice(8))) })}
            caption={several ? `${t.calendar(view.month)}, ${t.amountsIn(currency)}` : undefined}
          />
          <DayKeys chosen={chosen} />
          <CalendarKey t={t} view={view} currency={currency} chosen={chosen} />
        </article>
        <div className="stack">
          <article className="panel section" id="day-panel" aria-live="polite">
            <DayPanel t={t} day={day} accounts={view.accounts} />
          </article>
          <Questions t={t} questions={own.questions} failed={own.failed} canAnswer={hasRequiredRole(user, "operator")} />
        </div>
      </section>
      <article className="panel section">
        <Months
          t={t}
          months={view.months[currency]}
          scale={view.scales.month[currency]}
          currency={currency}
          thisMonth={thisMonth}
          href={(path) => (several ? href(`${path}${path.includes("?") ? "&" : "?"}currency=${currency}`) : href(path))}
        />
      </article>
    </AlmanacShell>
  );
}
