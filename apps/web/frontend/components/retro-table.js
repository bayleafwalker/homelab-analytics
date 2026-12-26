import React, { Children, cloneElement, isValidElement } from "react";

// <RetroTable> gives a retro page's plain <thead>/<tbody> what <ResponsiveTable>
// gives the rest of the site: a scroll region the keyboard can reach, and at
// phone width one slip per row, each value beside its column's name.

const elements = (node) =>
  Children.toArray(node).flatMap((child) =>
    !isValidElement(child) ? [] : child.type === React.Fragment ? elements(child.props.children) : [child]
  );

// A month, date or time stays on one line where there is room.
const isDate = (value) => typeof value === "string" && /^\d{4}-\d\d/.test(value);

function rowWithLabels(row, headers) {
  let column = 0;
  return cloneElement(row, {}, elements(row.props.children).map((cell) => {
    const at = column;
    const span = Number(cell.props.colSpan || 1);
    column += span;
    const mark = at === 0 ? { "data-primary": "true" } : { "data-label": span === 1 ? headers[at] : undefined };
    if (isDate(cell.props.children)) mark.className = "figure";
    return cloneElement(cell, mark, <span className="rtableValue">{cell.props.children}</span>);
  }));
}

export function RetroTable({ label, children }) {
  const [head, body] = elements(children);
  const rows = elements(body.props.children);
  if (rows.length === 0) return <div className="retroEmptyState">Nothing here yet.</div>;
  const headers = elements(elements(head.props.children)[0].props.children).map((cell) =>
    typeof cell.props.children === "string" ? cell.props.children : undefined
  );
  return (
    <div className="rtable retroTableWrap" role="region" aria-label={label} tabIndex={0}>
      <table className="retroTable">
        {head}
        {cloneElement(body, {}, rows.map((row) => rowWithLabels(row, headers)))}
      </table>
    </div>
  );
}
