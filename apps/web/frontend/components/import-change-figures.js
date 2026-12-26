import React from "react";

import { formatMoney } from "@/lib/format";

function monthName(month) {
  return new Date(`${month}-01T00:00:00Z`).toLocaleString("en-GB", {
    month: "long",
    year: "numeric",
    timeZone: "UTC"
  });
}

export function MonthChanges({ months }) {
  return (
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
          {months.map((row) => (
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
  );
}
