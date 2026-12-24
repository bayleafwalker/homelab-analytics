import React from "react";
import Link from "next/link";

import { unpublishedPublications, uploadsFor } from "../lib/unpublished";

export function UnpublishedNotice() {
  const needed = uploadsFor(unpublishedPublications());
  if (needed.length === 0) return null;
  return (
    <div className="section" role="status" data-testid="unpublished-notice">
      <p>
        Some of this page has no data yet. Upload {needed.join(", ")} to fill it.{" "}
        <Link className="inlineLink" href="/upload">
          Go to upload
        </Link>
      </p>
    </div>
  );
}
