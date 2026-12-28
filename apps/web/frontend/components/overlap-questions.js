"use client";

import React, { useState } from "react";

import { formatDay, formatMoney } from "@/lib/format";
import { ResponsiveTable } from "@/components/responsive-table";
import {
  EACH,
  EVERY,
  NEW,
  chosenTwice,
  countName,
  countValue,
  fieldName,
  likelyName,
  sortQuestions,
  withSuggestions
} from "@/lib/overlap-answers";

function Booking({ row }) {
  return (
    <span className="overlapBooking">
      <b>{row.payee}</b>
      <span>
        {formatDay(row.booked_at)}, {formatMoney(row.amount, row.currency)}
      </span>
    </span>
  );
}

function Choice({ row, value, chosen, onChoose, required, children }) {
  return (
    <label className="checkboxRow">
      <input
        type="radio"
        name={fieldName(row.key)}
        value={value}
        checked={chosen === value}
        onChange={() => onChoose(row.key, value)}
        required={required}
      />
      {children}
    </label>
  );
}

function Question({ row, candidates, chosen, onChoose, twice, required }) {
  return (
    <fieldset className="entityCard overlapQuestion" data-testid="overlap-question">
      <legend className="srOnly">
        {row.payee}, {formatDay(row.booked_at)}, {formatMoney(row.amount, row.currency)}
      </legend>
      <div className="stack compactStack">
        <div className="metricLabel">In {row.file_name}</div>
        <Booking row={row} />
      </div>
      <div className="stack compactStack">
        <div className="metricLabel">It is</div>
        {candidates.map((candidate) => (
          <Choice key={candidate.key} row={row} value={candidate.key} chosen={chosen} onChoose={onChoose} required={required}>
            <span className="overlapBooking">
              <span>the same as</span>
              <Booking row={candidate} />
              <span className="muted">in {candidate.file_name}</span>
            </span>
          </Choice>
        ))}
        <Choice row={row} value={NEW} chosen={chosen} onChoose={onChoose} required={required}>
          <span>another booking: count both</span>
        </Choice>
        {twice.has(chosen) ? (
          <p className="warnText">You chose this booking for another row too. It can be only one.</p>
        ) : null}
      </div>
    </fieldset>
  );
}

const listed = (rows) => {
  if (rows.length > 40) return `${formatDay(rows[0].booked_at)} to ${formatDay(rows.at(-1).booked_at)}`;
  const days = rows.map((row) => formatDay(row.booked_at));
  const times = new Map();
  for (const day of days) times.set(day, (times.get(day) || 0) + 1);
  return [...times].map(([day, count]) => (count > 1 ? `${day} (${count} times)` : day)).join(", ");
};

/** The rows of one kind of file, a line for each file and payee. */
function Rows({ rows }) {
  const groups = new Map();
  for (const row of rows) {
    const name = `${row.payee} in ${row.file_name}`;
    groups.set(name, [...(groups.get(name) || []), row]);
  }
  return [...groups].map(([name, found]) => (
    <p key={name}>
      <b>{name}</b>, {found.length === 1 ? "1 row" : `${found.length} rows`}: {listed(found)}
    </p>
  ));
}

/** Equal amounts of which the days can't tell how many there were; a person can. */
function HowMany({ group, number, chosen, onChoose, children }) {
  const { rows, others, choices, months_open: monthsOpen } = group;
  const all = rows.length + others.length;
  const days = [...rows, ...others].map((row) => row.booked_at).sort();
  const name = countName(number);
  const option = (value, text) => (
    <label className="checkboxRow" key={text}>
      <input
        type="radio"
        name={name}
        value={value}
        checked={chosen === value}
        onChange={() => onChoose(name, value)}
        required
      />
      <span>{text}</span>
    </label>
  );
  return (
    <div className="stack overlapCount" data-testid="overlap-count">
      <fieldset className="entityCard stack compactStack">
        <legend className="srOnly">
          How many bookings of {formatMoney(rows[0].amount, rows[0].currency)}
        </legend>
        <h3>
          How many of these did you actually make? {formatMoney(rows[0].amount, rows[0].currency)} each,{" "}
          {formatDay(days[0])} to {formatDay(days.at(-1))}
        </h3>
        <Rows rows={rows} />
        <Rows rows={others} />
        <p className="muted">
          The dates alone can&apos;t tell which of these rows are the same.
          {monthsOpen
            ? " With the right number the total is right. Which month each belongs to is then the likeliest guess; decide one by one to be exact."
            : ""}
        </p>
        {choices.map((choice) =>
          option(
            countValue(choice),
            `${choice.bookings}: ${
              choice.bookings === all
                ? "all rows are different"
                : `${all - choice.bookings} ${all - choice.bookings === 1 ? "is" : "are"} in both files`
            }`
          )
        )}
        {option(EACH, "I decide one by one")}
      </fieldset>
      <div className="stack overlapEach">{children}</div>
    </div>
  );
}

/** The questions with a certain proposal, in one table with one answer. */
function Together({ questions, every, onEvery }) {
  const likely = withSuggestions(questions, {});
  const partner = ({ row, candidates }) => candidates.find((candidate) => candidate.key === likely[row.key]);
  const pick = (value, text) => (
    <label className="checkboxRow">
      <input
        type="radio"
        name={EVERY.field}
        value={value}
        checked={every === value}
        onChange={() => onEvery(value)}
        required
      />
      <span>{text}</span>
    </label>
  );
  const alone = questions.filter((question) => !partner(question)).length;
  return (
    <div className="stack" data-testid="overlap-together">
      <ResponsiveTable
        label="What is likely the same"
        rows={questions}
        rowKey={({ row }) => row.key}
        columns={[
          {
            key: "row",
            header: `In ${questions[0].row.file_name}`,
            primary: true,
            cell: ({ row }) => `${formatDay(row.booked_at)}, ${row.payee}`
          },
          {
            key: "partner",
            header: "Likely the same as",
            cell: (question) => {
              const found = partner(question);
              return found
                ? `${formatDay(found.booked_at)}, ${found.payee} in ${found.file_name}`
                : "none of the others: a booking of its own";
            }
          },
          {
            key: "amount",
            header: "Amount",
            align: "end",
            cell: ({ row }) => formatMoney(row.amount, row.currency)
          }
        ]}
      />
      {questions.map(({ row }) => (
        <input key={row.key} type="hidden" name={likelyName(row.key)} value={likely[row.key]} />
      ))}
      <fieldset className="entityCard stack compactStack">
        <legend className="srOnly">One answer for all of them</legend>
        {pick(
          EVERY.likely,
          alone
            ? `As in the table: ${questions.length - alone} count once, ${alone} on their own`
            : "They are the same, as in the table: each counts once"
        )}
        {pick(EVERY.apart, "They are all different bookings: count both of each")}
        {pick(EVERY.each, "I decide one by one")}
      </fieldset>
    </div>
  );
}

const SEND = {
  waiting: "Import this file",
  taken_back: "Bring it back",
  counts: "Save"
};

/**
 * What the files make certain gets one answer together, equal amounts near the
 * end of a file a number, and the rest an answer each. Nothing is chosen beforehand; the browser alone shows the single ones. `near` are the
 * pairs of two days that were made without asking and can be corrected here.
 */
export function OverlapQuestions({ runId, state, questions, repeated = [], near, requestId, children }) {
  const [chosen, setChosen] = useState({});
  const [every, setEvery] = useState(null);
  const [apart, setApart] = useState({});
  const choose = (key, value) => setChosen((now) => ({ ...now, [key]: value }));
  const [counts, setCounts] = useState({});
  const asked = sortQuestions({ questions, repeated });
  // What is shown one by one now; an answer that covers several rows hides them.
  const open = [
    ...asked.single,
    ...(every === EVERY.each ? asked.together : []),
    ...asked.repeated.flatMap((group, n) => (counts[countName(n)] === EACH ? group.questions : []))
  ].map(({ row }) => row.key);
  const twice = chosenTwice(Object.fromEntries(open.map((key) => [key, chosen[key] || NEW])));
  const one = ({ row, candidates }) => (
    <Question
      key={row.key}
      row={row}
      candidates={candidates}
      chosen={chosen[row.key]}
      onChoose={choose}
      twice={twice}
      required={open.includes(row.key)}
    />
  );
  return (
    <form className="stack" action={`/runs/${runId}/overlap/answer`} method="post">
      <input type="hidden" name="request_id" value={requestId} />
      <input type="hidden" name="state" value={state} />
      {questions.length ? (
        <article className="panel section stack">
          <div className="sectionHeader">
            <div>
              <div className="eyebrow">To decide</div>
              <h2>
                {questions.length === 1
                  ? "Is this one booking or two?"
                  : `${questions.length} bookings: one or two?`}
              </h2>
            </div>
          </div>
          {asked.together.length ? (
            <div className="stack">
              <Together questions={asked.together} every={every} onEvery={setEvery} />
              <div className="stack overlapOneByOne">{asked.together.map(one)}</div>
            </div>
          ) : null}
          {asked.repeated.map((group, n) => (
            <HowMany
              key={group.rows[0].key}
              group={group}
              number={n}
              chosen={counts[countName(n)]}
              onChoose={(name, value) => setCounts((now) => ({ ...now, [name]: value }))}
            >
              {group.questions.map(one)}
            </HowMany>
          ))}
          {asked.single.length ? <div className="stack">{asked.single.map(one)}</div> : null}
        </article>
      ) : null}
      {near.length ? (
        <article className="panel section stack">
          <div className="sectionHeader">
            <div>
              <div className="eyebrow">Counted once</div>
              <h2>The same payee and amount, taken for one booking</h2>
            </div>
          </div>
          <p className="muted">
            They are a few days apart, often a purchase and the day the bank booked it, or near the
            end of both files. If one of these is really two bookings, say so.
          </p>
          {near.map(({ row, partner }) => (
            <div className="entityCard overlapQuestion" key={row.key}>
              <input type="hidden" name="paired" value={row.key} />
              <div className="stack compactStack">
                <Booking row={row} />
                <span>
                  and {formatDay(partner.booked_at)} in {partner.file_name}
                </span>
              </div>
              <label className="checkboxRow">
                <input
                  type="checkbox"
                  name={fieldName(row.key)}
                  value={NEW}
                  checked={Boolean(apart[row.key])}
                  onChange={(event) => {
                    const { checked } = event.target;
                    setApart((now) => ({ ...now, [row.key]: checked }));
                  }}
                />
                <span>These are two bookings: count both</span>
              </label>
            </div>
          ))}
        </article>
      ) : null}
      <div className="buttonRow">
        <button className="primaryButton inlineButton" type="submit" disabled={twice.size > 0}>
          {SEND[state]}
        </button>
        {children}
      </div>
    </form>
  );
}
