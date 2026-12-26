// What the take-back pages work out from a preview and the month view.

/** The month the picture shows: this one if the file touches it, else its latest. */
export function pictureMonth(days, thisMonth) {
  const months = days.map((day) => day.date.slice(0, 7)).sort();
  return months.includes(thisMonth) ? thisMonth : months.at(-1) || thisMonth;
}

/**
 * The picture with the file's rows in it, and the share of each day that is
 * theirs. ``adding``: the view does not hold them yet.
 */
export function withFileRows(view, days, currency, adding) {
  const found = new Map(days.filter((day) => day.currency === currency).map((day) => [day.date, day]));
  const from = adding ? "after" : "before";
  const without = adding ? "before" : "after";
  const parts = {};
  const shown = view.days.map((day) => {
    const change = found.get(day.date);
    if (!change) return day;
    const part = {
      in: Math.max(0, Number(change[`in_${from}`]) - Number(change[`in_${without}`])),
      out: Math.max(0, Number(change[`out_${from}`]) - Number(change[`out_${without}`]))
    };
    if (part.in || part.out) parts[day.date] = part;
    return {
      ...day,
      figures: {
        ...day.figures,
        [currency]: { ...day.figures[currency], in: change[`in_${from}`], out: change[`out_${from}`] }
      }
    };
  });
  // With nothing loaded there is no scale yet: the file's own days give one.
  const scale =
    view.scales.day[currency] ||
    Math.max(0, ...[...found.values()].flatMap((day) => [Number(day[`in_${from}`]), Number(day[`out_${from}`])]));
  const scales = { ...view.scales, day: { ...view.scales.day, [currency]: scale } };
  return { view: { ...view, days: shown, scales }, parts };
}

/**
 * One side of a month's sum, or null for "not known". An amount that is there
 * is said even when the month is not known.
 */
export function monthSide(row, kind, side) {
  const value = row[`${kind}_${side}`];
  return row[`known_${side}`] || Number(value) !== 0 ? value : null;
}

/** A kept file's figure; "0" and "none" are how the preview says nothing is there. */
export function headlineFigure(t, value, currency) {
  if (value === "none" || value === "0") return null;
  return currency ? t.money(value, currency) : t.price(value);
}

/** Accounts that will not show every day of a month, and did before. */
export function newlyMissing(month, gone) {
  return month.missing_after.filter((name) => !month.missing_before.includes(name) && !gone.includes(name));
}
