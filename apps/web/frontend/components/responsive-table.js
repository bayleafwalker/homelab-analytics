import React from "react";

// A foldable table with more rows than this shows its first 12 (primitives.css).
const FOLD_ABOVE = 24;

const DATE_OR_TIME =
  /(\d{4}-\d\d-\d\d(?:[T ]\d\d:\d\d(?::\d\d(?:\.\d+)?)?(?: ?(?:Z|UTC|[+-]\d\d(?::?\d\d)?))?)?|^\d{4}-\d\d$)/;

const joined = (parts) =>
  parts.map((part, index) => (
    <React.Fragment key={index}>
      {index ? <wbr /> : null}
      {part}
    </React.Fragment>
  ));

// A long identifier may break after a separator, and a long run of letters
// and digits every eight, so that no column has to be wider than that.
function identifier(token) {
  return joined(token.split(/(?<=[-_./:])/).flatMap((part) => (part.length < 16 ? [part] : part.match(/.{1,8}/g))));
}

function dateOrTime(value) {
  const [date, ...time] = value.split(/(?=[T ])/);
  const figure = (part) => <span className="figure">{part}</span>;
  return joined(time.length ? [figure(date), figure(time.join(""))] : [figure(date)]);
}

// A cell's content, with dates and times each in one piece (a line may break
// between the two) and long identifiers given places to break.
export function unbroken(node) {
  if (Array.isArray(node)) return React.Children.map(node, unbroken);
  if (React.isValidElement(node)) {
    const { children } = node.props;
    if (children === undefined || ["select", "option", "textarea"].includes(node.type)) return node;
    return React.cloneElement(node, undefined, unbroken(children));
  }
  if (typeof node !== "string") return node;
  const pieces = node.split(DATE_OR_TIME);
  if (pieces.length === 1 && !/\S{16}/.test(node)) return node;
  return pieces.map((piece, index) => (
    <React.Fragment key={index}>
      {index % 2
        ? dateOrTime(piece)
        : piece.split(/(\S{16,})/).map((token, at) => (at % 2 ? <React.Fragment key={at}>{identifier(token)}</React.Fragment> : token))}
    </React.Fragment>
  ));
}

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
//   rowHeader?: boolean         the cell is the row's <th scope="row">
//   width?: string              optional CSS width hint for wide layout
// }]
// caption is for screen readers only unless showCaption; rowProps(row, index)
// returns extra attributes for that row's <tr>. A long foldable schedule shows
// its first rows and the rest behind a <details>, without script.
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
                const Cell = column.rowHeader ? "th" : "td";
                return (
                  <Cell
                    key={column.key}
                    scope={column.rowHeader ? "row" : undefined}
                    data-label={column.hideLabel || column.primary ? undefined : column.header}
                    data-primary={column.primary ? "true" : undefined}
                    data-align={column.align || "start"}
                  >
                    <span className="rtableValue">{unbroken(content) ?? <span className="muted">—</span>}</span>
                  </Cell>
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
    <div className="rtableFold">
      {table}
      <details>
        <summary style={{ cursor: "pointer", color: "var(--text-2)" }}>Show all {rows.length} rows</summary>
      </details>
    </div>
  );
}
