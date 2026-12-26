import Link from "next/link";
import React from "react";

import { formatDay, formatMoney } from "@/lib/format";

const ERRORS = {
  answered: "This was already answered.",
  changed: "This was already changed.",
  gone: "There is no question about this payment any more.",
  failed: "It could not be saved. Try again.",
  preview: "The effect could not be calculated, so nothing was changed. Try again."
};

export function ownAccountError(code) {
  return code ? ERRORS[code] || ERRORS.failed : "";
}

function total(totals) {
  return (totals || []).map((t) => formatMoney(t.amount, t.currency)).join(" and ");
}

function payments(count) {
  return `${count} payment${count === 1 ? "" : "s"}`;
}

/** One line on other pages while a question is open. */
export function OwnAccountNotice({ questions }) {
  if (!questions?.length) return null;
  return (
    <p className="panel section" data-testid="own-account-notice">
      Some payments may count twice.{" "}
      <Link className="inlineLink" href="/review#own-accounts">
        {questions.length === 1
          ? "Is an account yours? Answer one question."
          : `Are some accounts yours? Answer ${questions.length} questions.`}
      </Link>
    </p>
  );
}

export function confirmHref(question, accountId) {
  const query = new URLSearchParams({
    run: question.run_id,
    row: String(question.row_number),
    account: accountId
  });
  return `/review/own-account?${query}`;
}

/** The id is made when the page is drawn, so a double click is one change. */
export function AnswerForm({ question, accountId, label, primary = false }) {
  return (
    <form action="/review/own-account/answer" method="post">
      <input type="hidden" name="run_id" value={question.run_id} />
      <input type="hidden" name="row_number" value={question.row_number} />
      <input type="hidden" name="account_id" value={accountId || ""} />
      <input type="hidden" name="request_id" value={crypto.randomUUID()} />
      <button className={primary ? "primaryButton inlineButton" : "ghostButton"} type="submit">
        {label}
      </button>
    </form>
  );
}

function Question({ question, canAnswer }) {
  return (
    <div className="stack compactStack" data-testid="own-account-question">
      <h3 style={{ margin: 0 }}>Is the account ending {question.ends} yours?</h3>
      {question.accounts.map((account) => (
        <p key={account.account_id} style={{ margin: 0 }}>
          {payments(account.count)} to {question.payee} ({total(account.totals)}){" "}
          {account.count === 1 ? "matches" : "match"} money in on {account.account_id}.
        </p>
      ))}
      <p className="muted" style={{ margin: 0 }}>
        If it is yours, {question.accounts.every((a) => a.count === 1) ? "it counts" : "they count"} twice until you say so.
      </p>
      {canAnswer ? (
        <div className="buttonRow">
          {question.accounts.map((account) => (
            <Link
              key={account.account_id}
              className={question.accounts.length === 1 ? "primaryButton inlineButton" : "ghostButton"}
              href={confirmHref(question, account.account_id)}
            >
              Yes, it is {account.account_id}
            </Link>
          ))}
          <AnswerForm question={question} label="No, it is someone else's" />
        </div>
      ) : null}
    </div>
  );
}

export function OwnAccountChangeButton({ answer, back }) {
  const action = answer.taken_back ? "bring-back" : "take-back";
  return (
    <form action={`/review/own-account/${answer.answer_id}/${action}`} method="post">
      <input type="hidden" name="back" value={back} />
      <input type="hidden" name="request_id" value={crypto.randomUUID()} />
      <button
        className="ghostButton"
        type="submit"
        aria-label={`${answer.taken_back ? "Bring back" : "Take back"} the answer about the account ending ${answer.ends}`}
      >
        {answer.taken_back ? "Bring back" : "Take back"}
      </button>
    </form>
  );
}

export function answerWords(own, accountId) {
  return own ? `yours, ${accountId}` : "someone else's";
}

function effect(answer) {
  if (answer.taken_back) return "Taken back. It changes no figure.";
  if (!answer.own) return "No figure changes, and you are not asked again.";
  if (answer.no_file) {
    return `No file of ${answer.account_id} counts now, so nothing is left out. If that account has another name now, take this answer back and choose again.`;
  }
  return answer.left_out_count
    ? `${payments(answer.left_out_count)} (${total(answer.left_out_totals)}) ${answer.left_out_count === 1 ? "is" : "are"} not counted as spending, and the money in on ${answer.account_id} is not counted as income.`
    : "No payment is left out now.";
}

/** Payments to an own account whose money in is not in that account's files. */
export function NotFoundPayments({ answers, month }) {
  const missing = (answers || [])
    .filter((answer) => answer.own && !answer.taken_back)
    .flatMap((answer) =>
      answer.not_found
        .filter((payment) => !month || payment.booked_at.startsWith(month))
        .map((payment) => ({ ...payment, account: answer.account_id, answer: answer.answer_id }))
    );
  if (!missing.length) return null;
  return (
    <div data-testid="own-account-not-found">
      <p>These payments still count as money out:</p>
      <ul className="stack compactStack">
        {missing.map((payment, index) => (
          <li key={`${payment.answer}-${index}`}>
            Paid to your {payment.account}, not found in its file: {formatDay(payment.booked_at)},{" "}
            {formatMoney(payment.amount, payment.currency)}
          </li>
        ))}
      </ul>
    </div>
  );
}

/** After a take-back or bring-back: only what is true of the figures now. */
export function OwnAccountChanged({ change, later }) {
  const words = { "taken-back": "Taken back.", "brought-back": "Brought back." }[change];
  if (!words) return null;
  const figures = {
    "taken-back": "The figures are as before your answer.",
    "brought-back": "Your answer counts again."
  }[change];
  return (
    <div className="successBanner" role="status">
      {words} {later ? "The figures will follow in a moment." : figures}
    </div>
  );
}

/** What the answer just given did, with the way back. */
export function OwnAccountResult({ answer, canAnswer, later }) {
  if (!answer) return null;
  return (
    <div className="successBanner" role="status" data-testid="own-account-result">
      <p>
        Saved. The account ending {answer.ends} is {answerWords(answer.own, answer.account_id)}.{" "}
        {later ? "The figures will follow in a moment." : effect(answer)}
        {!later && !answer.no_file && answer.not_found.length
          ? ` ${payments(answer.not_found.length)} to it still ${answer.not_found.length === 1 ? "counts" : "count"} as money out: not found in the file of ${answer.account_id}.`
          : ""}
      </p>
      {canAnswer && !answer.taken_back ? (
        <OwnAccountChangeButton answer={answer} back="/review" />
      ) : null}
    </div>
  );
}

/** The section at the top of Review; absent when there is nothing to say. */
export function OwnAccountSection({ questions, answers, canAnswer }) {
  if (!questions?.length && !answers?.length) return null;
  return (
    <article className="panel section stack" id="own-accounts">
      <div className="sectionHeader">
        <div>
          <div className="eyebrow">Your accounts</div>
          <h2>Payments between your own accounts</h2>
        </div>
      </div>
      {questions.map((question) => (
        <Question key={`${question.run_id}-${question.row_number}`} question={question} canAnswer={canAnswer} />
      ))}
      {answers.length ? (
        <ul className="stack compactStack" data-testid="own-account-answers">
          {answers.map((answer) => (
            <li key={answer.answer_id}>
              <div>
                Account ending {answer.ends}
                {answer.payee ? ` (${answer.payee})` : ""}: {answerWords(answer.own, answer.account_id)}.{" "}
                {effect(answer)}
              </div>
              {canAnswer ? <OwnAccountChangeButton answer={answer} back="/review" /> : null}
            </li>
          ))}
        </ul>
      ) : null}
      <NotFoundPayments answers={answers} />
    </article>
  );
}

const CHANGES = {
  answered: "Answered",
  taken_back: "Answer taken back",
  brought_back: "Answer brought back"
};

/** The answers as lines of the History of files, one per change. */
export function ownAccountHistory(answers) {
  return (answers || []).flatMap((answer) =>
    answer.changes.map((change, number) => ({
      seq: change.seq,
      at: change.at,
      actor: change.actor,
      what:
        change.own === null || change.own === undefined
          ? CHANGES[change.action]
          : `${CHANGES[change.action]}: ${answerWords(change.own, change.account_id)}`,
      subject: `Account ending ${answer.ends}${answer.payee ? ` (${answer.payee})` : ""}`,
      // Only the newest line offers a change.
      answer: number === answer.changes.length - 1 ? answer : null
    }))
  );
}
