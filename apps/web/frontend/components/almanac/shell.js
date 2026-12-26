import Link from "next/link";
import React from "react";

import { UnpublishedNotice } from "@/components/unpublished-notice";
import { hasRequiredRole, navEntriesForUser } from "@/lib/nav-model";

// Pages that are not built yet in the new look lead to today's pages.
const LINKS = [
  ["now", "/"],
  ["money", "/reports"],
  ["agreements", "/loans"],
  ["home", "/utilities"],
  ["history", "/runs/changes"]
];

export function AlmanacShell({ user, t, href, current, children }) {
  const taken = new Set(LINKS.map(([, path]) => path).concat("/overview"));
  const others = navEntriesForUser(user).filter((entry) => !taken.has(entry.href));
  return (
    <div className="alm" lang={t.lang}>
      <a className="skip" href="#main-content">
        {t.skip}
      </a>
      <header className="top">
        <Link className="kname" href={href("/")}>
          Kotona
        </Link>
        <nav className="nav" aria-label={t.main}>
          {LINKS.map(([key, path]) => (
            <Link key={key} href={href(path)} aria-current={current === key ? "page" : undefined}>
              {t.nav[key]}
            </Link>
          ))}
        </nav>
        {hasRequiredRole(user, "operator") ? (
          <Link className="button bring" href="/upload">
            {t.nav.bring}
          </Link>
        ) : null}
      </header>
      <main id="main-content" tabIndex={-1}>
        <UnpublishedNotice words={t.unpublished} />
        {children}
      </main>
      <footer className="foot">
        <p>
          <Link href="/overview">{t.overview}</Link>
        </p>
        <details>
          <summary>{t.more}</summary>
          <ul className="everything">
            {others.map((entry) => (
              <li key={entry.href}>
                <Link href={entry.href} lang="en" prefetch={false}>
                  {entry.label}
                </Link>
              </li>
            ))}
            <li>
              <Link href="/retro" prefetch={false}>
                {t.retro}
              </Link>
            </li>
          </ul>
        </details>
        <form action="/auth/logout" method="post" className="row">
          <span>
            {user.username} / {user.role}
          </span>
          <button type="submit">{t.signOut}</button>
        </form>
      </footer>
    </div>
  );
}
