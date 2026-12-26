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
  const parts = {};
  const shown = view.days.map((day) => {
    const change = found.get(day.date);
    if (!change) return day;
    const from = adding ? "after" : "before";
    const without = adding ? "before" : "after";
    parts[day.date] = {
      in: Math.max(0, Number(change[`in_${from}`]) - Number(change[`in_${without}`])),
      out: Math.max(0, Number(change[`out_${from}`]) - Number(change[`out_${without}`]))
    };
    return {
      ...day,
      figures: {
        ...day.figures,
        [currency]: { ...day.figures[currency], in: change[`in_${from}`], out: change[`out_${from}`] }
      }
    };
  });
  return { view: { ...view, days: shown }, parts };
}

/** Accounts that will not show every day of a month, and did before. */
export function newlyMissing(month, gone) {
  return month.missing_after.filter((name) => !month.missing_before.includes(name) && !gone.includes(name));
}
