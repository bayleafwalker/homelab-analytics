import Link from "next/link";
import React from "react";

import { AnswerForm, confirmHref } from "@/components/own-accounts";

/** The open own-account questions, answered by the routes /review uses. */
export function Questions({ t, questions, canAnswer, failed }) {
  if (failed) return <p className="errorBanner">{t.questionsUnread}</p>;
  if (!questions.length) return null;
  return (
    <section className="panel section" aria-labelledby="questions">
      <h2 id="questions">{t.questions(questions.length)}</h2>
      <ul className="list">
        {questions.map((question) => (
          <li key={`${question.run_id}-${question.row_number}`} className="stack compactStack">
            <h3>{t.isItYours(question.ends)}</h3>
            {question.accounts.map((account) => (
              <p key={account.account_id} className="muted">
                {t.paymentsMatch(
                  account.count,
                  question.payee,
                  t.join(account.totals.map((total) => t.money(total.amount, total.currency))),
                  account.account_id
                )}
              </p>
            ))}
            <p className="muted">{t.twice}</p>
            {canAnswer ? (
              <div className="buttonRow">
                {question.accounts.map((account) => (
                  <Link key={account.account_id} className="ghostButton" href={confirmHref(question, account.account_id)}>
                    {t.yes(account.account_id)}
                  </Link>
                ))}
                <AnswerForm question={question} label={t.no} />
              </div>
            ) : null}
          </li>
        ))}
      </ul>
    </section>
  );
}
