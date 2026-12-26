import React from "react";
import Link from "next/link";

import { isActivePath, navGroupsForUser, paletteEntriesForUser } from "../lib/nav-model";
import { CommandPalette } from "./command-palette";
import { NavToggle } from "./nav-toggle";
import { UnpublishedNotice } from "./unpublished-notice";

const RAIL_ID = "shell-rail";

const asIs = (href) => href;

/**
 * ``words`` puts the shell in the page's own language (lib/almanac/texts.js); without
 * it the shell is English. ``linkTo`` lets a page keep its language in the links.
 */
export function AppShell({ currentPath, user, title, eyebrow, lede, lang, words, linkTo = asIs, children }) {
  const groups = navGroupsForUser(user);
  // "/runs/changes" is under "/runs": only the nearest entry is the current page.
  const current = groups
    .flatMap((group) => group.entries)
    .filter((entry) => isActivePath(entry.href, currentPath))
    .sort((a, b) => b.href.length - a.href.length)[0];
  const labelOf = (entry) => words?.pages[entry.href] || entry.label;
  const paletteEntries = paletteEntriesForUser(user).map((entry) => ({
    ...entry,
    href: linkTo(entry.href),
    label: labelOf(entry),
    section: words?.sections[entry.section] || entry.section
  }));
  return (
    <div className="shell" lang={lang}>
      <a className="skipLink" href="#main-content">
        {words?.skip || "Skip to content"}
      </a>
      <header className="rail" id={RAIL_ID} data-open="false">
        <Link href={linkTo("/")} className="wordmark" aria-label={words?.home || "Kotona home"}>
          Kotona
        </Link>
        <CommandPalette entries={paletteEntries} currentPath={linkTo(currentPath)} words={words?.palette} />
        <nav className="railNav" aria-label={words?.primary || "Primary"}>
          {groups.map((group) => (
            <div className="railGroup" key={group.id}>
              <p className="railGroupLabel" id={`rail-group-${group.id}`}>
                {words?.sections[group.label] || group.label}
              </p>
              <ul className="railList" aria-labelledby={`rail-group-${group.id}`}>
                {group.entries.map((item) => {
                  const active = item === current;
                  return (
                    <li key={item.href}>
                      <Link
                        href={linkTo(item.href)}
                        className="navLink"
                        data-active={active}
                        aria-current={active ? "page" : undefined}
                      >
                        {labelOf(item)}
                      </Link>
                    </li>
                  );
                })}
              </ul>
            </div>
          ))}
        </nav>
        {user ? (
          <div className="railFooter">
            <span className="userBadge">
              {user.username} / {user.role}
            </span>
            <div className="railFooterActions">
              <Link className="ghostButton" href="/retro">
                Retro
              </Link>
              <form action="/auth/logout" method="post">
                <button className="ghostButton" type="submit">
                  {words?.signOut || "Sign Out"}
                </button>
              </form>
            </div>
          </div>
        ) : null}
      </header>
      <main className="page shellMain" id="main-content" tabIndex={-1}>
        <div className="mobileBar">
          <Link href={linkTo("/")} className="wordmark">
            Kotona
          </Link>
          <NavToggle controls={RAIL_ID} words={words?.menu} />
        </div>
        <header className="topbar">
          <div className="brand">
            <div className="eyebrow">{eyebrow || "Household operating picture"}</div>
            <h1>{title || "Homelab Analytics"}</h1>
            {lede ? <div className="lede">{lede}</div> : null}
          </div>
        </header>
        <UnpublishedNotice words={words?.unpublished} />
        {children}
      </main>
    </div>
  );
}
