"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef } from "react";

const STEPS = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7 };

function shifted(day, count) {
  return new Date(Date.parse(`${day}T00:00:00Z`) + count * 86400000).toISOString().slice(0, 10);
}

/**
 * With script the calendar is one tab stop and arrow keys move between its days.
 * The days stay plain links, so nothing here is needed to open one.
 */
export function DayKeys({ chosen }) {
  const router = useRouter();
  const opened = useRef(chosen);

  useEffect(() => {
    const days = [...document.querySelectorAll("a.day")];
    const current = days.find((day) => day.dataset.day === chosen) || days[0];
    days.forEach((day) => {
      day.tabIndex = day === current ? 0 : -1;
    });
    // On a phone the panel is below the calendar: a press should show it.
    const panel = document.getElementById("day-panel");
    if (opened.current !== chosen && panel && panel.getBoundingClientRect().top > window.innerHeight - 90) {
      panel.scrollIntoView({ block: "center" });
    }
    opened.current = chosen;
  });

  useEffect(() => {
    function onKeyDown(event) {
      const day = event.target.closest?.("a.day");
      const step = STEPS[event.key];
      if (!day || !step || event.ctrlKey || event.altKey || event.metaKey) return;
      const next = document.querySelector(`a.day[data-day="${shifted(day.dataset.day, step)}"]`);
      if (!next) return;
      event.preventDefault();
      day.tabIndex = -1;
      next.tabIndex = 0;
      next.focus();
      router.replace(next.getAttribute("href"), { scroll: false });
    }
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [router]);

  return null;
}
