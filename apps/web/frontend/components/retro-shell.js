import React from "react";
import Link from "next/link";
import { UnpublishedNotice } from "./unpublished-notice";

function navItemsForUser(user) {
  const items = [
    { href: "/retro", label: "Overview", prefix: "/retro" },
    { href: "/retro/money", label: "Money", prefix: "/retro/money" },
    { href: "/retro/utilities", label: "Utilities", prefix: "/retro/utilities" },
    { href: "/retro/operations", label: "Operations", prefix: "/retro/operations" },
    // The Ops console is a reader surface outside /retro; it shares the CRT
    // vocabulary, so the retro shell links straight to it.
    { href: "/console", label: "Console", prefix: "/console" },
  ];
  if (user?.role === "admin") {
    items.push(
      { href: "/retro/control", label: "Control", prefix: "/retro/control" },
      { href: "/retro/control/catalog", label: "Catalog", prefix: "/retro/control/catalog" },
      { href: "/retro/control/execution", label: "Execution", prefix: "/retro/control/execution" },
      { href: "/retro/control/policies", label: "Policies", prefix: "/retro/control/policies" },
      { href: "/retro/control/agents", label: "Agents", prefix: "/retro/control/agents" },
      { href: "/retro/terminal", label: "Terminal", prefix: "/retro/terminal" },
    );
  } else if (user?.role === "operator") {
    // Operators review the proposal queue, as in the classic shell.
    items.push({ href: "/retro/control/agents", label: "Agents", prefix: "/retro/control/agents" });
  }
  return items;
}

function isActive(currentPath, item) {
  if (item.href === "/retro") {
    return currentPath === "/retro";
  }
  return currentPath === item.href || currentPath.startsWith(`${item.prefix}/`);
}

export function RetroShell({
  currentPath,
  user,
  title,
  eyebrow,
  lede,
  renderedAt,
  children
}) {
  const navItems = navItemsForUser(user);
  const stamp = renderedAt || new Date().toISOString().replace("T", " ").slice(0, 19);

  return (
    <main className="retroPage">
      <header className="retroHeader retroPanel">
        <div className="retroBrand">
          <div className="retroEyebrow">{eyebrow || "Parallel Retro Shell"}</div>
          <h1>{title || "Homelab Analytics // CRT"}</h1>
          {lede ? <p className="retroLede">{lede}</p> : null}
        </div>
        <div className="retroChrome">
          <div className="retroStatusBar" aria-label="Retro status strip">
            <span className="retroStatusCell">LINK: STABLE</span>
            <span className="retroStatusCell">RENDERER: WEB-CRT</span>
            <span className="retroStatusCell">STAMP: {stamp}</span>
          </div>
          <nav className="retroNav" aria-label="Retro navigation">
            {navItems.map((item) => (
              <Link
                key={item.href}
                href={item.href}
                className="retroNavLink"
                data-active={isActive(currentPath, item)}
              >
                {item.label}
              </Link>
            ))}
          </nav>
          <div className="retroActionRow">
            <Link className="retroActionLink" href="/">
              Classic
            </Link>
            <span className="retroUserBadge">
              {user ? `${user.username} / ${user.role}` : "no sign-in"}
            </span>
            <form action="/auth/logout" method="post">
              <button className="retroActionButton" type="submit">
                Sign Out
              </button>
            </form>
          </div>
        </div>
      </header>
      <UnpublishedNotice />
      <section className="retroStack">{children}</section>
    </main>
  );
}
