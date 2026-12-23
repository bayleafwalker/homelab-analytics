import React from "react";

import { StatePanel } from "./state-panel";
import { ATTENTION_KINDS } from "../lib/attention";
import { formatDay, formatMoney, toNumber } from "../lib/format";

const BACK = { href: "/review", label: "Back to the review queue" };

function factText(row, field, format) {
  const value = row[field];
  if (value === null || value === undefined || value === "") return "Unknown";
  if (format === "day") return formatDay(value);
  if (format === "money") return formatMoney(value, row.currency);
  // Unit prices need their published decimals; two would round 0.0849 away.
  if (format === "price") return `${toNumber(value) ?? value} ${row.currency || ""}`.trim();
  return String(value);
}

// `record` is the result of getAttentionRecord: { status, rows }.
export function AttentionRecordView({ kind, record }) {
  if (record.status === "not_found") {
    return (
      <StatePanel tone="empty" title="Not in the current report" action={BACK}>
        <p>This item is no longer open, or the link is incomplete. Past months do not keep item details.</p>
      </StatePanel>
    );
  }
  if (record.status === "denied") {
    return (
      <StatePanel tone="error" title="You don't have access to this item" action={BACK}>
        <p>Ask an admin for access to household reports.</p>
      </StatePanel>
    );
  }
  if (record.status !== "ok") {
    return (
      <StatePanel tone="error" title="This item can't be shown right now" action={BACK}>
        <p>Its source report is unavailable, so we can&apos;t tell whether the item is still open. Try again shortly.</p>
      </StatePanel>
    );
  }
  const { facts } = ATTENTION_KINDS[kind];
  return (
    <div className="stack">
      {record.rows.map((row, index) => (
        <article className="panel section" key={index}>
          <dl className="recordFacts">
            {facts.map(([label, field, format]) => (
              <div key={field}>
                <dt>{label}</dt>
                <dd>{factText(row, field, format)}</dd>
              </div>
            ))}
          </dl>
        </article>
      ))}
    </div>
  );
}
