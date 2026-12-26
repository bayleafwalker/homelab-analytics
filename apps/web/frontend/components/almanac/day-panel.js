import React from "react";

const SHOWN = 8;

function Rows({ t, rows }) {
  return (
    <ul className="list pay">
      {rows.map((row, index) => (
        <li key={index}>
          <span className="who">
            {row.payee}{" "}
            <span className="muted">
              {row.account}
              {row.own_move ? `, ${t.ownMove}` : ""}
            </span>
          </span>
          <span className="numMono">{t.money(row.amount, row.currency, { signed: true })}</span>
        </li>
      ))}
    </ul>
  );
}

/** One day: its rows, and what is not known of it. */
export function DayPanel({ t, day, accounts }) {
  const missing = new Set(day.missing.map((entry) => entry.account));
  const quiet =
    day.state === "later"
      ? []
      : accounts.map((a) => a.name).filter((name) => !missing.has(name) && !day.rows.some((r) => r.account === name));
  return (
    <>
      <h2 className="dayh">
        {t.dayLong(day.date)}
        {day.holiday ? `, ${t.holidayName(day.holiday)}` : ""}
      </h2>
      {day.rows.length ? <Rows t={t} rows={day.rows.slice(0, SHOWN)} /> : null}
      {day.rows.length > SHOWN ? (
        <details key={day.date}>
          <summary>{t.rows(day.count)}</summary>
          <Rows t={t} rows={day.rows.slice(SHOWN)} />
        </details>
      ) : null}
      <div className="know">
        {day.state === "later" ? <p>{t.dayLater}</p> : null}
        {day.state === "known" && !day.rows.length ? <p>{t.noPayments}</p> : null}
        {quiet.length && day.state !== "none" && (day.state === "some" || day.rows.length) ? (
          <p>{t.noRowsFrom(quiet)}</p>
        ) : null}
        {day.state === "none" ? <p>{t.dayNone}</p> : null}
        {day.missing.map((entry) => (
          <p key={entry.account}>
            <b>{t.notKnownLabel}</b>{" "}
            {t.missing(entry.account, {
              knownTo: entry.known_to && t.dayShort(entry.known_to),
              rows: entry.known_to_basis === "rows",
              knownFrom: entry.known_from && t.dayShort(entry.known_from)
            })}
          </p>
        ))}
      </div>
    </>
  );
}
