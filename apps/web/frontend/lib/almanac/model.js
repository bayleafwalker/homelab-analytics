// What the Almanac pages work out from the month view. Nothing here formats or fetches.

export function shiftMonth(month, count) {
  const date = new Date(Date.UTC(Number(month.slice(0, 4)), Number(month.slice(5, 7)) - 1 + count, 1));
  return date.toISOString().slice(0, 7);
}

export function lastOfMonth(month) {
  const date = new Date(Date.UTC(Number(month.slice(0, 4)), Number(month.slice(5, 7)), 0));
  return date.toISOString().slice(0, 10);
}

export function weekdayOf(day) {
  return (new Date(`${day}T00:00:00Z`).getUTCDay() + 6) % 7;
}

/** ISO week number. */
export function weekOf(day) {
  const thursday = new Date(`${day}T00:00:00Z`);
  thursday.setUTCDate(thursday.getUTCDate() + 3 - weekdayOf(day));
  return 1 + Math.floor((thursday - Date.UTC(thursday.getUTCFullYear(), 0, 1)) / 604800000);
}

/** The days of a month view in weeks from Monday; null where the month has no day. */
export function weeksOf(days) {
  const cells = [...Array(weekdayOf(days[0].date)).fill(null), ...days];
  while (cells.length % 7) cells.push(null);
  return Array.from({ length: cells.length / 7 }, (_, i) => cells.slice(i * 7, i * 7 + 7));
}

/** A square's side as a share of the largest, and whether the amount is beyond it. */
export function squareOf(value, scale) {
  const amount = Number(value);
  if (!(amount > 0) || !(Number(scale) > 0)) return null;
  const share = amount / Number(scale);
  return { k: Math.sqrt(Math.min(share, 1)).toFixed(3), over: share > 1.001 };
}

/** One currency's day: what came in, went out, and whether only own money moved. */
export function dayMoney(day, currency) {
  const found = day.figures?.[currency];
  const moneyIn = Number(found?.in || 0);
  const out = Number(found?.out || 0);
  return { in: moneyIn, out, moveOnly: !moneyIn && !out && Boolean(found?.moves) };
}

/** What is known of one account between two days, from its periods. */
export function knownBetween(periods, first, until) {
  const inside = periods.filter((period) => period.from <= until && period.to >= first);
  if (!inside.length) {
    const before = periods.filter((period) => period.to < first).at(-1);
    return { state: "none", to: before?.to, rows: before?.basis === "rows" };
  }
  const parts = inside.map((period) => ({
    from: period.from > first ? period.from : null,
    to: period.to < until ? period.to : null,
    rows: period.basis === "rows"
  }));
  const whole = parts.length === 1 && !parts[0].from && !parts[0].to;
  // Known to the very end, but only because the file's last row is there.
  const endsOnRow = whole && inside[0].to === until && inside[0].basis === "rows";
  return { state: whole ? "whole" : "part", parts, endsOnRow };
}
