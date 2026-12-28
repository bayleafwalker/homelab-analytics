import Link from "next/link";
import React from "react";

/** What changed or stays uncertain in the sums, in a line each; Review has the rest. */
export function ToLookAt({ t, recounts, overlaps }) {
  const recounted = recounts.reduce((sum, recount) => sum + recount.bookings.length, 0);
  const { files = [], waiting = [] } = overlaps;
  const undecided = files.reduce((sum, file) => sum + file.questions, 0);
  const held = waiting.reduce((sum, file) => sum + file.bookings, 0);
  if (!recounted && !undecided && !waiting.length) return null;
  return (
    <section className="panel section stack compactStack" data-testid="to-look-at">
      {waiting.length ? (
        <p>
          {t.waiting(waiting.length, held)}{" "}
          <Link className="inlineLink" href="/review#waiting">
            {t.decide}
          </Link>
        </p>
      ) : null}
      {recounted ? (
        <p>
          {t.recounted(recounted)}{" "}
          <Link className="inlineLink" href="/review#recount">
            {t.seeWhy}
          </Link>
        </p>
      ) : null}
      {undecided ? (
        <p>
          {t.undecided(undecided)}{" "}
          <Link className="inlineLink" href="/review#shared">
            {t.decide}
          </Link>
        </p>
      ) : null}
    </section>
  );
}
