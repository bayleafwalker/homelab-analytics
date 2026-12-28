import Link from "next/link";
import React from "react";

function Decide({ runId, canAnswer }) {
  if (!canAnswer) return null;
  return (
    <Link className="inlineLink" href={`/runs/${runId}/overlap`}>
      Decide
    </Link>
  );
}

/** Files of which nothing counts until somebody has answered. */
function WaitingFiles({ waiting, canAnswer }) {
  return (
    <article className="panel section stack" data-testid="waiting-files" id="waiting">
      <div className="sectionHeader">
        <div>
          <div className="eyebrow">Not imported yet</div>
          <h2>{waiting.length === 1 ? "A file is waiting for you" : `${waiting.length} files are waiting for you`}</h2>
        </div>
      </div>
      <ul className="stack compactStack">
        {waiting.map((file) => (
          <li key={file.run_id}>
            {file.file_name}:{" "}
            {file.bookings === 1 ? "its 1 booking doesn't" : `its ${file.bookings} bookings don't`} count
            yet. Some may already be here from another file.{" "}
            <Decide runId={file.run_id} canAnswer={canAnswer} />
          </li>
        ))}
      </ul>
    </article>
  );
}

/** What nobody has decided about files that share bookings. */
export function OpenOverlaps({ files, waiting, canAnswer }) {
  return (
    <>
      {waiting?.length ? <WaitingFiles waiting={waiting} canAnswer={canAnswer} /> : null}
      {files?.length ? <CountedFiles files={files} canAnswer={canAnswer} /> : null}
    </>
  );
}

/** Files that count while nobody has said which of their bookings are shared. */
function CountedFiles({ files, canAnswer }) {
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
            <Decide runId={file.run_id} canAnswer={canAnswer} />
          </li>
        ))}
      </ul>
    </article>
  );
}
