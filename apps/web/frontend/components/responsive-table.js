import React from "react";

// A value that is nothing but a date or a timestamp is never broken mid-way.
const DATE_VALUE = /^\d{4}-\d\d(-\d\d)?([T ][\d:.+-]+(Z| ?UTC)?)?$/;
// Above this many rows a foldable table starts closed.
const FOLD_ABOVE = 24;

// <ResponsiveTable> — one table that reads at phone width.
//
// Wide screens get an ordinary <table> inside a focusable scroll region.
// Under 600px each row becomes a ledger slip: the primary column is the slip's
// title and every other cell is a "label ..... value" line, the label taken
// from the column header (data-label). The markup stays a real table, so
// screen readers keep row and column semantics at every width.
//
// columns: [{
//   key: string,
//   header: string,             column header and phone-width label
//   cell?: (row, index) => node defaults to row[key]
//   primary?: boolean           title of the phone-width slip (one column)
//   align?: "start" | "end"     "end" for figures
//   hideLabel?: boolean         no phone-width label (actions, status dots)
//   width?: string              optional CSS width hint for wide layout
// }]
// caption is for screen readers only unless showCaption; rowProps(row, index)
// returns extra attributes for that row's <tr>. foldable puts a long schedule
// behind a closed <details> that states the row count.
export function ResponsiveTable({ columns, rows, rowKey, label, caption, empty = null, dense = false, showCaption = false, rowProps, foldable = false }) {
  if (!rows || rows.length === 0) return empty;
  const keyOf = typeof rowKey === "function" ? rowKey : (row, index) => (rowKey ? row[rowKey] : index);
  const table = (
    <div className="rtable" role="region" aria-label={label} tabIndex={0} data-dense={dense ? "true" : "false"}>
      <table>
        {caption ? <caption className={showCaption ? undefined : "srOnly"}>{caption}</caption> : null}
        <thead>
          <tr>
            {columns.map((column) => (
              <th
                key={column.key}
                scope="col"
                data-align={column.align || "start"}
                style={column.width ? { width: column.width } : undefined}
              >
                {column.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, index) => (
            <tr key={keyOf(row, index)} {...rowProps?.(row, index)}>
              {columns.map((column) => {
                const content = column.cell ? column.cell(row, index) : row[column.key];
                return (
                  <td
                    key={column.key}
                    data-label={column.hideLabel || column.primary ? undefined : column.header}
                    data-primary={column.primary ? "true" : undefined}
                    data-align={column.align || "start"}
                    data-date={typeof content === "string" && DATE_VALUE.test(content) ? "true" : undefined}
                  >
                    <span className="rtableValue">{content ?? <span className="muted">—</span>}</span>
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
  if (!foldable || rows.length <= FOLD_ABOVE) return table;
  return (
    <details>
      <summary style={{ cursor: "pointer", color: "var(--text-2)" }}>{rows.length} rows</summary>
      {table}
    </details>
  );
}
