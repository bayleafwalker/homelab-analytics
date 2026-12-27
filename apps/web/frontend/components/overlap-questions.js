"use client";

import React, { useState } from "react";

import { formatDay, formatMoney } from "@/lib/format";
import { NEW, chosenTwice, fieldName, withSuggestions } from "@/lib/overlap-answers";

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

function Question({ row, candidates, chosen, onChoose, twice }) {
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
          <Choice key={candidate.key} row={row} value={candidate.key} chosen={chosen} onChoose={onChoose} required>
            <span className="overlapBooking">
              <span>the same as</span>
              <Booking row={candidate} />
              <span className="muted">in {candidate.file_name}</span>
            </span>
          </Choice>
        ))}
        <Choice row={row} value={NEW} chosen={chosen} onChoose={onChoose} required>
          <span>another booking: count both</span>
        </Choice>
        {twice.has(chosen) ? (
          <p className="warnText">You chose this booking for another row too. It can be only one.</p>
        ) : null}
      </div>
    </fieldset>
  );
}

const SEND = {
  waiting: "Import this file",
  taken_back: "Bring it back",
  counts: "Save"
};

/**
 * Every question side by side. Nothing is chosen beforehand; `near` are the
 * pairs of two days that were made without asking and can be corrected here.
 */
export function OverlapQuestions({ runId, state, questions, near, requestId, children }) {
  const [chosen, setChosen] = useState({});
  const [apart, setApart] = useState({});
  const choose = (key, value) => setChosen((now) => ({ ...now, [key]: value }));
  const left = questions.filter(({ row }) => !chosen[row.key]).length;
  const twice = chosenTwice(chosen);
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
          {questions.length > 1 ? (
            <div className="buttonRow">
              <button
                className="ghostButton"
                type="button"
                disabled={!left}
                onClick={() => setChosen((now) => withSuggestions(questions, now))}
              >
                {left ? `Fill in the likely answer for ${left}` : "All are answered"}
              </button>
              <span className="muted">Then look through them before you go on.</span>
            </div>
          ) : null}
          {questions.map(({ row, candidates }) => (
            <Question
              key={row.key}
              row={row}
              candidates={candidates}
              chosen={chosen[row.key]}
              onChoose={choose}
              twice={twice}
            />
          ))}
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
