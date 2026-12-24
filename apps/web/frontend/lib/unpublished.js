import * as React from "react";

// One set per server render. Outside a render (route handlers, unit tests)
// React has no cache, and every call gets its own throwaway set.
const perRender = typeof React.cache === "function" ? React.cache : (make) => make;
const seen = perRender(() => new Set());

export function unpublishedPublication(status, body) {
  if (status !== 404 || body?.code !== "publication_not_published") return null;
  return String(body.publication ?? "");
}

export function noteUnpublished(publication) {
  seen().add(publication);
}

export function unpublishedPublications() {
  return [...seen()];
}

// First match wins, so the narrower sources come before bank transactions.
const SOURCES = [
  [/battery|service_health|workload|homelab|home_automation|ha_/, "Home Assistant states"],
  [/subscription|upcoming_fixed/, "a subscriptions file"],
  [/contract|electricity|tariff/, "a contract prices file"],
  [/utility|usage/, "utility bills and usage"],
  [/loan|repayment/, "loan repayments"],
  [/budget/, "a budget file"],
  [/cashflow|transaction|spend|balance|affordability|cost|overview|attention|significant|category|counterparty|anomal|operating/, "a bank account statement"],
];

export function uploadsFor(publications) {
  const needed = publications.map(
    (name) => SOURCES.find(([pattern]) => pattern.test(name))?.[1] ?? "more data"
  );
  return [...new Set(needed)].sort();
}
