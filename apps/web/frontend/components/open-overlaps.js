import Link from "next/link";
import React from "react";

/** Files that count while nobody has said which of their bookings are shared. */
export function OpenOverlaps({ files, canAnswer }) {
  if (!files?.length) return null;
  return (
    <article className="panel section stack" data-testid="open-overlaps" id="shared">
      <div className="sectionHeader">
        <div>
          <div className="eyebrow">Shared bookings</div>
          <h2>These may count twice</h2>
        </div>
      </div>
      <ul className="stack compactStack">
        {files.map((file) => (
          <li key={file.run_id}>
            {file.questions === 1 ? "1 booking" : `${file.questions} bookings`} in {file.file_name} may
            also be in the bank&apos;s own file.{" "}
            {canAnswer ? (
              <Link className="inlineLink" href={`/runs/${file.run_id}/overlap`}>
                Decide
              </Link>
            ) : null}
          </li>
        ))}
      </ul>
    </article>
  );
}
