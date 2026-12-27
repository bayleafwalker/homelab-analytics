import Link from "next/link";
import React from "react";

/** What changed or stays uncertain in the sums, in a line each; Review has the rest. */
export function ToLookAt({ t, recounts, overlaps }) {
  const recounted = recounts.reduce((sum, recount) => sum + recount.bookings.length, 0);
  const undecided = overlaps.reduce((sum, file) => sum + file.questions, 0);
  if (!recounted && !undecided) return null;
  return (
    <section className="panel section stack compactStack" data-testid="to-look-at">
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
