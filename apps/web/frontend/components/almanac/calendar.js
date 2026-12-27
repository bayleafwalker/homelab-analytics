import Link from "next/link";
import React from "react";

import { dayMoney, squareOf, weekOf, weekdayOf, weeksOf } from "@/lib/almanac/model";

// From this amount the rounded figure is written beside the square on wide screens.
const WRITTEN_FROM = 200;
// Below this side a square is a dot, and the key says so.
const SMALL = 0.2;

/** What a day says to someone who does not see it. */
export function dayLabel(t, day, currency, today) {
  const money = dayMoney(day, currency);
  const says = [
    money.in ? t.saysIn(t.money(money.in, currency)) : "",
    money.out ? t.saysOut(t.money(money.out, currency)) : ""
  ]
    .filter(Boolean)
    .join(", ");
  const moved = money.moveOnly ? t.onlyMoves : says ? `${says}.` : "";
  const state =
    day.state === "later"
      ? t.later
      : day.state === "none"
        ? t.none
        : day.state === "some"
          ? `${t.partly(day.missing.map((m) => m.account))}${moved ? "" : ` ${t.noPaymentsKnown}`}`
          : moved
            ? ""
            : t.noPayments;
  const name = [t.dayLong(day.date), day.holiday && t.holidayName(day.holiday), day.date === today && t.today]
    .filter(Boolean)
    .join(", ");
  return [`${name}.`, moved, state].filter(Boolean).join(" ");
}

function Square({ value, scale, direction, part }) {
  const square = squareOf(value, scale);
  if (!square) return null;
  return (
    <i className={`sq ${direction}${square.over ? " over" : ""}`} style={{ "--k": square.k }}>
      {part ? (
        <i className="doubt" style={{ height: `${(Math.max(0.12, Math.min(part / value, 1)) * 100).toFixed(1)}%` }} />
      ) : null}
    </i>
  );
}

function Amount({ t, value, scale }) {
  const square = squareOf(value, scale);
  if (square?.over) return <b className="big">{t.compact(value)}</b>;
  return <b>{value >= WRITTEN_FROM ? t.money(value, null, { whole: true }) : null}</b>;
}

function Inside({ t, day, currency, scale, parts }) {
  const money = dayMoney(day, currency);
  const part = parts?.[day.date];
  return (
    <>
      <span className="n">{Number(day.date.slice(8))}</span>
      <span className="marks" aria-hidden="true">
        <Square value={money.in} scale={scale} direction="in" part={part?.in} />
        <Square value={money.out} scale={scale} direction="out" part={part?.out} />
        {money.moveOnly ? <i className="move" /> : null}
      </span>
      <span className="amts" aria-hidden="true">
        {money.in || money.out ? (
          <>
            <Amount t={t} value={money.in} scale={scale} />
            <Amount t={t} value={money.out} scale={scale} />
          </>
        ) : null}
      </span>
    </>
  );
}

/**
 * One month as a plain table, so it reads without style or script.
 * ``hrefFor`` makes each day a link; without it the picture is still.
 * ``parts`` hatches the share of a day's squares that a file holds.
 */
export function Calendar({ t, view, currency, chosen, hrefFor, parts, caption }) {
  const scale = view.scales.day[currency];
  return (
    <div className="tableRegion" role="region" aria-label={caption || t.calendar(view.month)} tabIndex={0}>
      <table className="cal">
        <caption>{caption || t.calendar(view.month)}</caption>
        <thead>
          <tr>
            <th scope="col" className="wk">
              <span className="wkname">{t.week}</span>
            </th>
            {t.weekdaysShort.map((short, index) => (
              <th key={short} scope="col" className={index === 6 ? "red" : undefined} abbr={t.weekdays[index]}>
                <span aria-hidden="true">{short}</span>
                <span className="srOnly">{t.weekdays[index]}</span>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {weeksOf(view.days).map((week) => (
            <tr key={week.find(Boolean).date}>
              <th scope="row" className="wk">
                <span className="srOnly">{t.week} </span>
                {weekOf(week.find(Boolean).date)}
              </th>
              {week.map((day, index) => {
                if (!day) return <td key={index} />;
                const red = day.holiday || weekdayOf(day.date) === 6;
                const state = day.state === "known" ? "all" : day.state;
                const className = `${state}${red ? " red" : ""}${day.date === view.today ? " today" : ""}`;
                const inside = <Inside t={t} day={day} currency={currency} scale={scale} parts={parts} />;
                const label = dayLabel(t, day, currency, view.today);
                return (
                  <td key={day.date} className={className}>
                    {hrefFor ? (
                      <Link
                        className="day"
                        href={hrefFor(day.date)}
                        scroll={false}
                        replace
                        prefetch={false}
                        data-day={day.date}
                        aria-current={day.date === chosen ? "date" : undefined}
                        aria-label={label}
                      >
                        {inside}
                      </Link>
                    ) : (
                      <>
                        <span className="day">{inside}</span>
                        <span className="srOnly">{label}</span>
                      </>
                    )}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** Only the marks that are on this calendar. */
export function CalendarKey({ t, view, currency, hatched, chosen }) {
  const scale = view.scales.day[currency];
  const money = view.days.map((day) => dayMoney(day, currency));
  const squares = money.flatMap((found) => [squareOf(found.in, scale), squareOf(found.out, scale)]).filter(Boolean);
  const states = new Set(view.days.map((day) => day.state));
  const marks = [
    money.some((found) => found.in) && ["in", <i key="m" className="sq in k" />],
    money.some((found) => found.out) && ["out", <i key="m" className="sq out k" />],
    squares.some((square) => square.over) && ["over", <i key="m" className="sq out over k" />],
    squares.some((square) => square.k < SMALL) && [
      "small",
      <React.Fragment key="m">
        <i className="sq in small" />
        <i className="sq out small" />
      </React.Fragment>
    ],
    money.some((found) => found.moveOnly) && ["move", <i key="m" className="move" />],
    view.days.some((day) => day.date === view.today) && ["today", <i key="m" className="chip bar" />],
    ["holiday", <b key="m" className="numMono red">7</b>],
    view.days.some((day) => day.date === chosen) && ["chosen", <i key="m" className="chip chosen" />],
    states.has("known") && ["all", <i key="m" className="chip all" />],
    states.has("some") && ["some", <i key="m" className="chip some" />],
    states.has("none") && ["none", <i key="m" className="chip none" />],
    states.has("later") && ["later", <i key="m" className="chip later" />]
  ].filter(Boolean);
  return (
    <ul className="key" aria-label={t.key.label}>
      {marks.map(([name, mark]) => (
        <li key={name}>
          <span aria-hidden="true" className="marked">
            {mark}
          </span>
          {t.key[name]}
        </li>
      ))}
      {hatched ? (
        <li>
          <span aria-hidden="true" className="marked">
            <i className="sq out k">
              <i className="doubt" style={{ height: "100%" }} />
            </i>
          </span>
          {t.hatchedKey}
        </li>
      ) : null}
    </ul>
  );
}
