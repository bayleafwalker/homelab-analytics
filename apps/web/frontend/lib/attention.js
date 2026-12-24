// Presentation of open attention items. The API returns them most urgent
// first with unknown priorities last (attention_priority.py). Keep that order:
// JavaScript compares strings by UTF-16 unit and would break ties differently.

// 3 = high, 2 = medium, 1 = low, as published in mart_open_attention_items.
const PRIORITIES = {
  3: { label: "urgent", tone: "warn", rank: "S1" },
  2: { label: "soon", tone: "warm", rank: "S2" },
  1: { label: "watch", tone: "neutral", rank: "S3" },
};
const UNKNOWN = { label: "priority unknown", tone: "neutral", rank: "S?" };

export function attentionPriority(severity) {
  return (typeof severity === "number" && PRIORITIES[severity]) || UNKNOWN;
}

// The kinds that have a source record in the current report, with the published
// facts their page shows. `money` fields are in the row's own currency.
export const ATTENTION_KINDS = {
  anomaly: {
    label: "Unusual transaction",
    facts: [
      ["Counterparty", "counterparty_name"],
      ["Booking date", "booking_date", "day"],
      ["Amount", "amount", "money"],
      ["Direction", "direction"],
      ["Anomaly type", "anomaly_type"],
      ["Reason", "anomaly_reason"],
      ["Transaction ID", "transaction_id"],
    ],
  },
  contract_review: {
    label: "Contract to review",
    facts: [
      ["Provider", "provider"],
      ["Utility", "utility_type"],
      ["Reason", "reason"],
      ["Current price", "current_price", "price"],
      ["Market reference", "market_reference", "price"],
      ["Contract ID", "contract_id"],
    ],
  },
  contract_renewal: {
    label: "Upcoming renewal",
    facts: [
      ["Contract", "contract_name"],
      ["Provider", "provider"],
      ["Utility", "utility_type"],
      ["Renewal date", "renewal_date", "day"],
      ["Days until renewal", "days_until_renewal"],
      ["Current price", "current_price", "price"],
      ["Contract ID", "contract_id"],
    ],
  },
  upcoming_cost: {
    label: "Upcoming payment",
    facts: [
      ["Contract", "contract_name"],
      ["Provider", "provider"],
      ["Expected amount", "expected_amount", "money"],
      ["Expected date", "expected_date", "day"],
      ["Frequency", "frequency"],
      ["Confidence", "confidence"],
      ["Charge ID", "charge_id"],
    ],
  },
};

export function isAttentionKind(kind) {
  return Object.hasOwn(ATTENTION_KINDS, kind);
}

// Item IDs are opaque and may hold slashes, so the ID travels as a query value
// rather than a path segment. Null when the item has no record page.
export function attentionHref(item) {
  if (!item?.item_id || !isAttentionKind(item.item_type)) return null;
  return `/review/${item.item_type}?${new URLSearchParams({ id: item.item_id })}`;
}
