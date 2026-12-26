import React, { Children, cloneElement, isValidElement } from "react";

// <RetroTable> gives a retro page's plain <thead>/<tbody> what <ResponsiveTable>
// gives the rest of the site: a scroll region the keyboard can reach, and at
// phone width one slip per row, each value beside its column's name.

const elements = (node) =>
  Children.toArray(node).flatMap((child) =>
    !isValidElement(child) ? [] : child.type === React.Fragment ? elements(child.props.children) : [child]
  );

function rowWithLabels(row, headers) {
  let column = 0;
  return cloneElement(row, {}, elements(row.props.children).map((cell) => {
    const at = column;
    const span = Number(cell.props.colSpan || 1);
    column += span;
    if (at === 0) return cloneElement(cell, { "data-primary": "true" });
    const label = span === 1 ? headers[at] : undefined;
    return cloneElement(cell, { "data-label": label }, <span className="rtableValue">{cell.props.children}</span>);
  }));
}

export function RetroTable({ label, children }) {
  const [head, body] = elements(children);
  const headers = elements(elements(head.props.children)[0].props.children).map((cell) =>
    typeof cell.props.children === "string" ? cell.props.children : undefined
  );
  return (
    <div className="rtable retroTableWrap" role="region" aria-label={label} tabIndex={0}>
      <table className="retroTable">
        {head}
        {cloneElement(body, {}, elements(body.props.children).map((row) => rowWithLabels(row, headers)))}
      </table>
    </div>
  );
}
