import React from "react";
import Link from "next/link";

import { Pill } from "./pill";
import { attentionHref, attentionPriority } from "../lib/attention";

export function AttentionPill({ severity }) {
  const { label, tone } = attentionPriority(severity);
  return <Pill tone={tone}>{label}</Pill>;
}

// `linked={false}` for past months: a record page shows the current report.
export function AttentionTitle({ item, linked = true, className = "inlineLink" }) {
  const href = linked ? attentionHref(item) : null;
  return href ? <Link className={className} href={href}>{item.title}</Link> : item.title;
}

// Compact list in the order received. Rows may repeat an ID, so keys carry the
// position too.
export function AttentionItems({ items, linked = true }) {
  return (
    <ul className="attentionItems">
      {items.map((item, index) => (
        <li key={`${item.item_id}-${index}`}>
          <AttentionPill severity={item.severity} />
          <div>
            <div className="attentionTitle"><AttentionTitle item={item} linked={linked} /></div>
            {item.source_domain && <div className="attentionDomain">{item.source_domain}</div>}
          </div>
        </li>
      ))}
    </ul>
  );
}
