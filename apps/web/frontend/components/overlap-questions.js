"use client";

import React, { useState } from "react";

import { formatDay, formatMoney } from "@/lib/format";
import { ResponsiveTable } from "@/components/responsive-table";
import { EVERY, NEW, chosenTwice, fieldName, likelyName, withSuggestions } from "@/lib/overlap-answers";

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

/** All questions of a file in one table with one answer, or one by one below. */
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
 * Several questions get one answer together, or one each. Nothing is chosen
 * beforehand; the browser alone shows the single ones. `near` are the
 * pairs of two days that were made without asking and can be corrected here.
 */
export function OverlapQuestions({ runId, state, questions, near, requestId, children }) {
  const [chosen, setChosen] = useState({});
  const [every, setEvery] = useState(null);
  const [apart, setApart] = useState({});
  const choose = (key, value) => setChosen((now) => ({ ...now, [key]: value }));
  const together = questions.length > 1;
  const oneByOne = !together || every === EVERY.each;
  const twice = oneByOne ? chosenTwice(chosen) : new Set();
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
          {together ? <Together questions={questions} every={every} onEvery={setEvery} /> : null}
          <div className="stack overlapOneByOne" data-together={together ? "true" : undefined}>
            {questions.map(({ row, candidates }) => (
              <Question
                key={row.key}
                row={row}
                candidates={candidates}
                chosen={chosen[row.key]}
                onChoose={choose}
                twice={twice}
                required={oneByOne}
              />
            ))}
          </div>
        </article>
      ) : null}
      {near.length ? (
        <article className="panel section stack">
          <div className="sectionHeader">
            <div>
              <div className="eyebrow">Counted once</div>
              <h2>The same payee and amount, a few days apart</h2>
            </div>
          </div>
          <p className="muted">
            Often a purchase and the day the bank booked it. If one of these is really two bookings,
            say so.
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
