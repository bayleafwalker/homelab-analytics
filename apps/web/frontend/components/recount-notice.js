import Link from "next/link";
import React from "react";

import { ResponsiveTable } from "@/components/responsive-table";
import { formatDay, formatMoney, formatMonth } from "@/lib/format";

const times = (count) => (count === 1 ? "once" : count === 2 ? "twice" : count ? `${count} times` : "not at all");

function why(booking) {
  if (booking.times_after > booking.times_before) {
    return "The file has this row more than once. Earlier versions counted equal rows of one file once; each one counts now.";
  }
  return "The same booking is in two files, written differently. It counts once now.";
}

function Files({ files }) {
  return files.map((file) => (
    <Link key={file.run_id} className="inlineLink" href={`/runs/${file.run_id}`}>
      {file.file_name}
    </Link>
  ));
}

/** What an update of the app counts differently, shown until somebody has seen it. */
export function RecountNotice({ recounts, canAnswer }) {
  return recounts.map(({ recount_id: id, made_at: madeAt, bookings, months }) => (
    <article className="panel section stack" data-testid="recount-notice" key={id} id="recount">
      <div className="sectionHeader">
        <div>
          <div className="eyebrow">Since the update on {formatDay(madeAt.slice(0, 10))}</div>
          <h2>
            {bookings.length === 1 ? "1 booking counts" : `${bookings.length} bookings count`} differently
          </h2>
        </div>
      </div>
      <ul className="stack compactStack">
        {months.map((month) => (
          <li key={`${month.month}-${month.currency}`}>
            {formatMonth(month.month)}:{" "}
            {month.expense_before !== month.expense_after
              ? `money out was ${formatMoney(month.expense_before, month.currency)} and is ${formatMoney(month.expense_after, month.currency)}. `
              : ""}
            {month.income_before !== month.income_after
              ? `Money in was ${formatMoney(month.income_before, month.currency)} and is ${formatMoney(month.income_after, month.currency)}.`
              : ""}
          </li>
        ))}
      </ul>
      <ResponsiveTable
        label="Bookings that count differently"
        rows={bookings}
        rowKey={(row, index) => `${row.booked_at}-${row.payee}-${index}`}
        columns={[
          {
            key: "booking",
            header: "Booking",
            primary: true,
            cell: (row) => `${formatDay(row.booked_at)}, ${row.payee}`
          },
          { key: "amount", header: "Amount", align: "end", cell: (row) => formatMoney(row.amount, row.currency) },
          {
            key: "counts",
            header: "Counted",
            cell: (row) => `${times(row.times_before)} before, ${times(row.times_after)} now`
          },
          { key: "why", header: "Why", cell: why },
          { key: "files", header: "File", cell: (row) => <Files files={row.files} /> }
        ]}
      />
      <p className="muted">
        Nothing was imported or removed. If two equal rows are really one payment, open the file, take
        it back, and upload it again without the extra row.
      </p>
      {canAnswer ? (
        <form action={`/review/recount/${encodeURIComponent(id)}`} method="post">
          <button className="ghostButton" type="submit">
            I have seen this
          </button>
        </form>
      ) : null}
    </article>
  ));
}
