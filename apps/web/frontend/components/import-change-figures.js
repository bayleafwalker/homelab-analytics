import React from "react";

import { formatMoney } from "@/lib/format";

function monthName(month) {
  return new Date(`${month}-01T00:00:00Z`).toLocaleString("en-GB", {
    month: "long",
    year: "numeric",
    timeZone: "UTC"
  });
}

function rows(count, one, many) {
  return `${count} ${count === 1 ? `row ${one}` : `rows ${many}`}`;
}

// A headline without a currency is a count.
function amount(value, currency) {
  return currency ? formatMoney(value, currency) : value;
}

/** What taking an import back, or bringing it back, does to the figures. */
export function ImportChangeFigures({ preview, takeBack }) {
  const replaced = preview.rows_replaced || 0;
  const headline = preview.headline || [];
  return (
    <>
      <p>
        {takeBack
          ? rows(preview.rows_changed, "goes away.", "go away.")
          : rows(preview.rows_changed, "comes back.", "come back.")}
        {replaced
          ? ` ${rows(replaced, "changes", "change")} to ${
              takeBack ? "another file's value." : "this file's value."
            }`
          : ""}
        {preview.rows_unchanged
          ? ` ${rows(preview.rows_unchanged, "stays as it is", "stay as they are")}, because another file has ${
              preview.rows_unchanged === 1 ? "it" : "them"
            } too.`
          : ""}
      </p>
      {preview.months.length ? (
        <div className="tableWrap">
          <table>
            <thead>
              <tr>
                <th>Month</th>
                <th>Money in</th>
                <th>Money out</th>
              </tr>
            </thead>
            <tbody>
              {preview.months.map((row) => (
                <tr key={`${row.month}-${row.currency}`}>
                  <td>{monthName(row.month)}</td>
                  <td>
                    {formatMoney(row.income_before, row.currency)} →{" "}
                    {formatMoney(row.income_after, row.currency)}
                  </td>
                  <td>
                    {formatMoney(row.expense_before, row.currency)} →{" "}
                    {formatMoney(row.expense_after, row.currency)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : headline.length ? (
        <ul className="stack compactStack">
          {headline.map((line) => (
            <li key={`${line.label}-${line.currency}`}>
              {line.label}: {amount(line.before, line.currency)} →{" "}
              {amount(line.after, line.currency)}
            </li>
          ))}
        </ul>
      ) : (
        <p>The totals stay the same.</p>
      )}
    </>
  );
}
