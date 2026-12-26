import Link from "next/link";
import { redirect } from "next/navigation";
import React from "react";

import { Calendar, CalendarKey } from "@/components/almanac/calendar";
import { DayKeys } from "@/components/almanac/day-keys";
import { DayPanel } from "@/components/almanac/day-panel";
import { Months } from "@/components/almanac/months";
import { Questions } from "@/components/almanac/questions";
import { AlmanacShell } from "@/components/almanac/shell";
import { knownBetween, lastOfMonth, shiftMonth } from "@/lib/almanac/model";
import { textsFor } from "@/lib/almanac/texts";
import {
  getAlmanacDay,
  getAlmanacMonth,
  getCurrentUser,
  getImportHistory,
  getOwnAccounts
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

function Heading({ t, view, currency }) {
  const current = view.month === view.today.slice(0, 7);
  const totals = view.totals[currency];
  const today = view.days.find((day) => day.date === view.today);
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
  const accountLines = <div className="trust">{lines}</div>;
  return (
    <div className={`mhead${current ? "" : " past-m"}`}>
      <div className="big" aria-hidden="true">
        {current ? Number(view.today.slice(8)) : t.monthShort(view.month)}
      </div>
      <div>
        {current ? (
          <p className="date">
            {t.dayLong(view.today)}
            {today?.holiday ? `, ${t.holidayName(today.holiday)}` : ""}
          </p>
        ) : null}
        <h1>{current ? t.soFar(view.month) : t.monthYear(view.month)}</h1>
        {known ? (
          <>
            <p className="sum">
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
          <p className="sum">{t.nothingKnownMonth}</p>
        )}
        {compare ? <div className="narrow">{versus}</div> : null}
      </div>
      {/* Wide screens read it beside the figures; a phone opens it. */}
      <div className="wide">
        {versus}
        {accountLines}
      </div>
      <details className="narrow">
        <summary>{totals && totals.accounts_whole < totals.accounts_total ? t.notAllKnown(view.month) : t.aboutAccounts}</summary>
        {compare && net ? <p>{net}</p> : null}
        {accountLines}
      </details>
    </div>
  );
}

export default async function NowPage({ searchParams }) {
  // Links from before the front page moved.
  if (searchParams?.asof) redirect(`/overview?asof=${encodeURIComponent(searchParams.asof)}`);
  const { t, href, asked } = textsFor(searchParams);
  const user = await getCurrentUser();
  const [read, own] = await Promise.all([monthView(searchParams?.month), getOwnAccounts()]);
  const unread = (failed) => (
    <AlmanacShell user={user} t={t} href={href} current="now">
      <div className="mhead">
        <div>
          <h1 className="sr">{t.nav.now}</h1>
          <p className="lead" role="status">
            {failed === "updating" ? t.updating : t.unread}
          </p>
        </div>
      </div>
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
      <AlmanacShell user={user} t={t} href={href} current="now">
        <div className="mhead">
          <div className="big" aria-hidden="true">
            {Number(view.today.slice(8))}
          </div>
          <div>
            <p className="date">{t.dayLong(view.today)}</p>
            <h1>{had ? t.noneCountsTitle : t.emptyTitle}</h1>
            <p className="lead">{had ? t.noneCountsLead : canBring ? t.emptyLead : t.emptyReader}</p>
            {had ? (
              <p>
                <Link className="tl" href={href("/runs/changes")}>
                  {t.seeHistory}
                </Link>
              </p>
            ) : null}
            {canBring ? (
              <p>
                <Link className="button primary" href="/upload">
                  {t.bringFile}
                </Link>
              </p>
            ) : null}
          </div>
        </div>
        <div className="sheet">
          <div className="two">
            <div>
              <Calendar t={t} view={view} />
              <CalendarKey t={t} view={view} />
            </div>
            <Questions t={t} questions={own.questions} failed={own.failed} canAnswer={hasRequiredRole(user, "operator")} />
          </div>
        </div>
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
    <AlmanacShell user={user} t={t} href={href} current="now">
      <Heading t={t} view={view} currency={currency} />
      <div className="sheet">
        <div className="two calp">
          <div>
            <div className="o1">
              <p className="mnav">
                {view.month > firstMonth ? (
                  <Link href={address({ month: earlier })} prefetch={false}>
                    <span aria-hidden="true">‹ </span>
                    <span className="sr">{t.previousMonth}: </span>
                    {t.month(earlier)}
                  </Link>
                ) : (
                  <span />
                )}
                {view.month < thisMonth ? (
                  <Link href={address({ month: later === thisMonth ? undefined : later })} prefetch={false}>
                    <span className="sr">{t.nextMonth}: </span>
                    {t.month(later)}
                    <span aria-hidden="true"> ›</span>
                  </Link>
                ) : null}
              </p>
              {several ? (
                <p className="row">
                  {t.inCurrency(currency)}
                  {view.currencies
                    .filter((code) => code !== currency)
                    .map((code) => (
                      <Link key={code} href={address({ month: searchParams?.month && view.month, currency: code })}>
                        {t.otherCurrency(code)}
                      </Link>
                    ))}
                </p>
              ) : null}
              <Calendar
                t={t}
                view={view}
                currency={currency}
                chosen={chosen}
                hrefFor={(date) => address({ month: view.month, day: String(Number(date.slice(8))) })}
                caption={several ? `${t.calendar(view.month)}, ${t.amountsIn(currency)}` : undefined}
              />
              <DayKeys chosen={chosen} />
            </div>
            <div className="o3">
              <CalendarKey t={t} view={view} currency={currency} chosen={chosen} />
            </div>
          </div>
          <div>
            <div className="o2" id="day-panel" aria-live="polite">
              <DayPanel t={t} day={day} accounts={view.accounts} />
            </div>
            <div className="o4">
              <Questions t={t} questions={own.questions} failed={own.failed} canAnswer={hasRequiredRole(user, "operator")} />
            </div>
          </div>
        </div>
      </div>
      <div className="sheet">
        <Months
          t={t}
          months={view.months[currency]}
          scale={view.scales.month[currency]}
          currency={currency}
          thisMonth={thisMonth}
          href={(path) => (several ? href(`${path}${path.includes("?") ? "&" : "?"}currency=${currency}`) : href(path))}
        />
      </div>
    </AlmanacShell>
  );
}
