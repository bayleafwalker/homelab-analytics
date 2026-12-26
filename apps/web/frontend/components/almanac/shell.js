import React from "react";

import { AppShell } from "@/components/app-shell";

// These two pages can be read in Finnish; the links to them keep the language.
const TRANSLATED = ["/", "/runs/changes"];

/** The site's shell, in the page's language. */
export function AlmanacShell({ t, href, children, ...shell }) {
  return (
    <AppShell
      {...shell}
      lang={t.lang}
      words={t.shell}
      linkTo={(path) => (TRANSLATED.includes(path) ? href(path) : path)}
    >
      <div className="almanac stack">{children}</div>
    </AppShell>
  );
}
