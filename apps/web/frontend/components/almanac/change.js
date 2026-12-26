import React from "react";

import { Calendar, CalendarKey } from "@/components/almanac/calendar";

/** A still month with the file's rows hatched. */
export function ChangePicture({ t, view, currency, parts, fresh, caption }) {
  return (
    <figure className={`pale${fresh ? " fresh" : ""}`}>
      <Calendar t={t} view={view} currency={currency} parts={parts} />
      <CalendarKey t={t} view={view} currency={currency} hatched />
      {caption ? <figcaption>{caption}</figcaption> : null}
    </figure>
  );
}

/**
 * The figures now and after. A sum nothing is known about reads "not known",
 * never zero.
 */
export function ChangeTable({ t, preview }) {
  const rows = [
    // Newest month first: the one people ask about.
    ...[...preview.months].reverse().flatMap((month) =>
      ["income", "expense"]
        .map((kind) => ({
          key: `${month.month}-${month.currency}-${kind}`,
          label: (kind === "income" ? t.monthIn : t.monthOut)(month.month),
          before: month.known_before ? t.money(month[`${kind}_before`], month.currency) : null,
          after: month.known_after ? t.money(month[`${kind}_after`], month.currency) : null
        }))
        .filter((row) => row.before !== row.after)
    ),
    ...(preview.headline || []).map((line) => {
      const show = (value) =>
        value === "none" ? null : line.currency ? t.money(value, line.currency) : value;
      return {
        key: `${line.label}-${line.currency}`,
        label: t.headline(line.label),
        before: show(line.before),
        after: show(line.after)
      };
    })
  ];
  if (!rows.length) return <p>{t.nothingChanges}</p>;
  return (
    <table className="chg">
      <thead>
        <tr>
          <th scope="col">
            <span className="sr">{t.figure}</span>
          </th>
          <th scope="col" className="n">
            {t.now}
          </th>
          <th scope="col" className="n">
            {t.after}
          </th>
        </tr>
      </thead>
      <tbody>
        {rows.map((row) => (
          <tr key={row.key}>
            <th scope="row">{row.label}</th>
            <td className="n">{row.before ?? t.notKnown}</td>
            <td className="n">{row.before === row.after ? t.noChange : <b>{row.after ?? t.notKnown}</b>}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
