import React from "react";

import { Calendar, CalendarKey } from "@/components/almanac/calendar";
import { ResponsiveTable } from "@/components/responsive-table";
import { headlineFigure, monthSide } from "@/lib/almanac/change";

/** A still month with the file's rows hatched. */
export function ChangePicture({ t, view, currency, parts, fresh, caption }) {
  return (
    <figure className={`pale${fresh ? " fresh" : ""}`}>
      <Calendar t={t} view={view} currency={currency} parts={parts} />
      <CalendarKey t={t} view={view} currency={currency} hatched={Object.keys(parts).length > 0} />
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
        .map((kind) => {
          const show = (side) => {
            const value = monthSide(month, kind, side);
            return value === null ? null : t.money(value, month.currency);
          };
          return {
            key: `${month.month}-${month.currency}-${kind}`,
            label: (kind === "income" ? t.monthIn : t.monthOut)(month.month),
            before: show("before"),
            after: show("after")
          };
        })
        .filter((row) => row.before !== row.after)
    ),
    ...(preview.headline || []).map((line) => ({
      key: `${line.label}-${line.currency}`,
      label: t.headline(line.label),
      before: headlineFigure(t, line.before, line.currency),
      after: headlineFigure(t, line.after, line.currency)
    }))
  ];
  if (!rows.length) return <p>{preview.days?.length ? t.daysChange : t.nothingChanges}</p>;
  return (
    <ResponsiveTable
      label={t.will}
      rows={rows}
      rowKey="key"
      columns={[
        { key: "label", header: <span className="srOnly">{t.figure}</span>, primary: true, rowHeader: true },
        { key: "before", header: t.now, align: "end", cell: (row) => row.before ?? t.notKnown },
        {
          key: "after",
          header: t.after,
          align: "end",
          cell: (row) => (row.before === row.after ? t.noChange : <b>{row.after ?? t.notKnown}</b>),
        },
      ]}
    />
  );
}
