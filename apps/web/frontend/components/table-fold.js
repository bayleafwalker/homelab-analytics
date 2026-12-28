"use client";

import React from "react";

// Folding hides hundreds of rows above the button: bring it back into view, or
// the reader is left somewhere below the table.
function keepInView(event) {
  const fold = event.currentTarget;
  const { top, bottom } = fold.getBoundingClientRect();
  if (!fold.open && (top < 0 || bottom > window.innerHeight)) fold.scrollIntoView({ block: "center" });
}

export function TableFold({ count }) {
  return (
    <details onToggle={keepInView}>
      <summary>
        <span className="whenClosed">Show all {count} rows</span>
        <span className="whenOpen">Show fewer rows</span>
      </summary>
    </details>
  );
}
