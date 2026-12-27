import React from "react";

import { ResponsiveTable } from "@/components/responsive-table";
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
    <ResponsiveTable
      label="These totals change"
      rows={months}
      rowKey={(row) => `${row.month}-${row.currency}`}
      columns={[
        { key: "month", header: "Month", primary: true, cell: (row) => monthName(row.month) },
        {
          key: "income",
          header: "Money in",
          align: "end",
          cell: (row) =>
            `${formatMoney(row.income_before, row.currency)} → ${formatMoney(row.income_after, row.currency)}`
        },
        {
          key: "expense",
          header: "Money out",
          align: "end",
          cell: (row) =>
            `${formatMoney(row.expense_before, row.currency)} → ${formatMoney(row.expense_after, row.currency)}`
        },
      ]}
    />
  );
}
