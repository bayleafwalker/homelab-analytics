import React from "react";
import Link from "next/link";

import { unpublishedPublications, uploadsFor } from "../lib/unpublished";

export function UnpublishedNotice({ words }) {
  const needed = uploadsFor(unpublishedPublications());
  if (needed.length === 0) return null;
  return (
    <div className="section" role="status" data-testid="unpublished-notice">
      <p>
        {words ? words.text(needed) : `Some of this page has no data yet. Upload ${needed.join(", ")} to fill it.`}{" "}
        <Link className="inlineLink" href="/upload">
          {words ? words.link : "Go to upload"}
        </Link>
      </p>
    </div>
  );
}
