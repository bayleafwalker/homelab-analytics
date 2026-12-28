import Link from "next/link";
import React from "react";

// Twelve months: in above the line, out below, one scale. Unknown is dots, never zero.
export function Months({ t, months, scale, currency, thisMonth, href }) {
  const max = Number(scale) || 0;
  const cut = (value) => value !== null && Number(value) > max * 1.001;
  const bar = (value, direction) =>
    value !== null && Number(value) > 0 ? (
      <i
        className={`mb ${direction}${cut(value) ? " cut" : ""}`}
        style={{ "--h": Math.min(Number(value) / max, 1).toFixed(4) }}
      />
    ) : null;
  const figure = (value) =>
    value === null ? (
      <>
        <span className="srOnly">{t.notKnown}</span>
        <span aria-hidden="true">?</span>
      </>
    ) : (
      <>
        <span className="full">{t.money(value, null, { whole: true })}</span>
        <span className="brief">{t.compact(value)}</span>
      </>
    );
  return (
    <>
      <div className="tableRegion monthsRegion" role="region" aria-label={t.months} tabIndex={0}>
        <table className="months">
          <caption>
            {t.months} <span className="muted">{t.inUnit(currency)}</span>
            <span className="key">
              <span>
                <i className="sq in k" aria-hidden="true" />
                {t.inAbove}
              </span>
              <span>
                <i className="sq out k" aria-hidden="true" />
                {t.outBelow}
              </span>
            </span>
          </caption>
          <thead>
            <tr>
              <td />
              {months.map((month) => (
                <th key={month.month} scope="col" className={month.month === thisMonth ? "cur" : undefined}>
                  <Link href={href(month.month === thisMonth ? "/" : `/?month=${month.month}`)} prefetch={false}>
                    <span className={`pic${month.in === null ? " none" : ""}`} aria-hidden="true">
                      <span className="up">{bar(month.in, "in")}</span>
                      <span className="dn">{bar(month.out, "out")}</span>
                    </span>
                    <span className="mn">
                      <span className="l3" aria-hidden="true">
                        {t.monthShort(month.month)}
                      </span>
                      <span className="srOnly">{t.monthYear(month.month)}</span>
                      {month.month === thisMonth ? <small>{t.so}</small> : null}
                    </span>
                  </Link>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {[
              ["in", t.inRow],
              ["out", t.outRow]
            ].map(([key, label]) => (
              <tr key={key}>
                <th scope="row">{label}</th>
                {months.map((month) => (
                  <td key={month.month}>{figure(month[key])}</td>
                ))}
              </tr>
            ))}
            <tr>
              <th scope="row">
                <span className="full">{t.accountsRow}</span>
                <span className="brief">{t.briefAccounts}</span>
              </th>
              {months.map((month) => (
                <td key={month.month} className={month.accounts_whole < month.accounts_total ? "less" : undefined}>
                  {month.accounts_whole === 0 && month.accounts_partly > 0 ? (
                    <span className="word">{t.partlyShort}</span>
                  ) : (
                    <>
                      {month.accounts_whole}
                      <span aria-hidden="true">/</span>
                      <span className="srOnly"> {t.of} </span>
                      {month.accounts_total}
                    </>
                  )}
                </td>
              ))}
            </tr>
          </tbody>
        </table>
      </div>
      <p className="muted">
        {t.monthsHelp} {months.some((month) => cut(month.in) || cut(month.out)) ? `${t.monthsCut} ` : ""}
        {t.monthsDots}
      </p>
    </>
  );
}
