import Link from "next/link";
import { redirect } from "next/navigation";
import React from "react";

import { ChangePicture, ChangeTable } from "@/components/almanac/change";
import { AlmanacShell } from "@/components/almanac/shell";
import { BlockedByNotice, ImportChangeButton, WaysToPutFilesBack } from "@/components/take-back";
import { newlyMissing, pictureMonth, withFileRows } from "@/lib/almanac/change";
import { textsFor } from "@/lib/almanac/texts";
import {
  getAlmanacMonth,
  getBlockingRun,
  getCurrentUser,
  getImportChangePreview,
  getImportHistory,
  getRun
} from "@/lib/backend";
import { roleOf } from "@/lib/role";

// What taking an import back, or bringing it back, does to the figures.
export default async function ImportChangePage(props) {
  const searchParams = await props.searchParams;
  const params = await props.params;
  const { t, href, asked } = textsFor(searchParams);
  const user = await getCurrentUser();
  const run = await getRun(params.runId);
  if (roleOf(user) === "reader" || !(run.can_take_back || run.can_bring_back)) {
    redirect(`/runs/${params.runId}`);
  }
  const takeBack = run.can_take_back;
  const action = takeBack ? "take-back" : "bring-back";
  const [{ preview, refusal, blockedByRunId, blockedReason }, history] = await Promise.all([
    getImportChangePreview(params.runId, action),
    getImportHistory()
  ]);
  const blockedBy = await getBlockingRun(blockedByRunId);
  const imported = history.entries.filter((entry) => entry.run_id === run.run_id).at(-1);

  // The figures come with the preview; only the picture needs the calendar.
  let picture = null;
  let calendarFailed = null;
  if (preview?.days?.length) {
    const today = await getAlmanacMonth();
    const month = today.view && pictureMonth(preview.days, today.view.today.slice(0, 7));
    const read = !today.view || month === today.view.month ? today : await getAlmanacMonth(month);
    calendarFailed = read.failed;
    if (read.view) {
      const currency = (preview.days.find((day) => day.date.startsWith(month)) || preview.days[0]).currency;
      picture = { currency, ...withFileRows(read.view, preview.days, currency, !takeBack) };
    }
  }
  const gone = preview?.accounts_gone || [];
  const added = preview?.accounts_added || [];
  const verb = takeBack ? t.takeBack : t.bringBack;
  const hatched = picture ? Object.keys(picture.parts).length : 0;
  // In the reader's language where the API says which refusal it is.
  const translated = refusal ? t.refusal(blockedReason, blockedByRunId) : null;

  return (
    <AlmanacShell
      user={user}
      t={t}
      href={href}
      currentPath="/runs/changes"
      title={t.changeTitle(takeBack, run.file_name)}
      eyebrow={t.historyTitle}
      lede={
        <>
          {imported ? (
            <div>
              {t.action.imported} {t.when(imported.at, history.timezone)}.{" "}
              {imported.actor ? t.by(imported.actor) : t.byUnknown}
            </div>
          ) : null}
          <div>
            {takeBack
              ? run.file_unreadable
                ? t.fileUnreadable
                : t.fileKept
              : refusal
                ? t.cantNow
                : t.countsAgain}
          </div>
        </>
      }
    >
      <article className="panel section stack">
        {refusal ? (
          <p className="errorBanner" lang={translated ? undefined : "en"}>
            {translated || refusal}
          </p>
        ) : null}
        {run.file_unreadable ? (
          <>
            <p>{takeBack ? t.tryFirst : t.putBack}</p>
            <WaysToPutFilesBack words={t.files} />
          </>
        ) : null}
        {blockedReason === "unreadable" ? (
          <BlockedByNotice blockedBy={blockedBy} reason={blockedReason} canChange words={t.files} />
        ) : null}
        {blockedBy?.can_take_back && blockedReason !== "unreadable" ? (
          <div className="stack compactStack" data-testid="blocked-by">
            <p>{t.takeFirst(blockedBy.file_name)}</p>
            <ImportChangeButton
              runId={blockedBy.run_id}
              action="take-back"
              label={t.takeThat(blockedBy.file_name)}
              lang={asked}
              primary
            />
          </div>
        ) : null}
        {calendarFailed ? <p>{calendarFailed === "updating" ? t.updating : t.unread}</p> : null}
        <div className={picture ? "almanacColumns" : undefined}>
          {picture ? (
            <ChangePicture
              t={t}
              view={picture.view}
              currency={picture.currency}
              parts={picture.parts}
              fresh={!takeBack}
              caption={hatched ? t.hatched(hatched, takeBack) : null}
            />
          ) : null}
          <div className="stack compactStack">
            {preview ? (
              <>
                <h2>{t.will}</h2>
                <ChangeTable t={t} preview={preview} />
                <p>
                  {takeBack ? t.goAway(preview.rows_changed) : t.comeBack(preview.rows_changed)}
                  {preview.rows_replaced ? ` ${t.replaced(preview.rows_replaced, takeBack)}` : ""}
                  {preview.rows_unchanged ? ` ${t.unchanged(preview.rows_unchanged)}` : ""}
                </p>
                {gone.length ? (
                  <p>
                    <b>{t.leaves(gone)}</b>
                  </p>
                ) : null}
                {added.length ? <p>{t.joins(added)}</p> : null}
                {preview.months.map((month) => {
                  const names = newlyMissing(month, [...gone, ...added]);
                  return names.length ? (
                    <p key={`${month.month}-${month.currency}`}>{t.notAll(t.monthYear(month.month), names)}</p>
                  ) : null;
                })}
              </>
            ) : null}
            <div className="buttonRow">
              {blockedReason === "needs_answers" ? (
                <Link className="primaryButton inlineButton" href={`/runs/${run.run_id}/overlap`}>
                  {t.decideShared}
                </Link>
              ) : null}
              {preview ? (
                <ImportChangeButton runId={run.run_id} action={action} label={verb} lang={asked} primary />
              ) : null}
              <Link className="ghostButton" href={href("/runs/changes")}>
                {t.leaveIt}
              </Link>
            </div>
          </div>
        </div>
      </article>
    </AlmanacShell>
  );
}
