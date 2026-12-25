import Link from "next/link";
import { redirect } from "next/navigation";

import { AppShell } from "@/components/app-shell";
import { ImportChangeFigures } from "@/components/import-change-figures";
import { BlockedByNotice, ImportChangeButton, WaysToPutFilesBack } from "@/components/take-back";
import {
  getBlockingRun,
  getCurrentUser,
  getImportChangePreview,
  getRun
} from "@/lib/backend";

// What taking an older import back, or bringing it back, does to the figures.
export default async function ImportChangePage({ params }) {
  const user = await getCurrentUser();
  const run = await getRun(params.runId);
  if (user.role === "reader" || !(run.can_take_back || run.can_bring_back)) {
    redirect(`/runs/${params.runId}`);
  }
  const takeBack = run.can_take_back;
  const { preview, refusal, blockedByRunId, blockedReason } = await getImportChangePreview(
    params.runId,
    takeBack ? "take-back" : "bring-back"
  );
  const blockedBy = await getBlockingRun(blockedByRunId);
  const verb = takeBack ? "Take back" : "Bring back";
  return (
    <AppShell
      currentPath="/runs"
      user={user}
      title={`${verb} ${run.file_name}?`}
      eyebrow="Files"
      lede={
        takeBack
          ? run.file_unreadable
            ? "Its stored file can't be read, so this can't be undone unless the file is put back."
            : "The file is kept, and you can bring it back."
          : refusal
            ? "It can't be brought back now."
            : "Its rows count again, and you can take it back again."
      }
    >
      <section className="panel section stack">
        {refusal ? <div className="errorBanner">{refusal}</div> : null}
        {run.file_unreadable ? (
          <>
            <p>{takeBack ? "Try these first:" : "Put the file back, then try again:"}</p>
            <WaysToPutFilesBack />
          </>
        ) : null}
        {blockedReason === "unreadable" ? (
          <BlockedByNotice blockedBy={blockedBy} reason={blockedReason} canChange />
        ) : null}
        {blockedBy?.can_take_back && blockedReason !== "unreadable" ? (
          <div className="stack compactStack" data-testid="blocked-by">
            <p>
              Take back{" "}
              <Link className="inlineLink" href={`/runs/${blockedBy.run_id}`}>
                {blockedBy.file_name}
              </Link>{" "}
              first, then bring this one back.
            </p>
            <div className="buttonRow">
              <ImportChangeButton
                runId={blockedBy.run_id}
                action="take-back"
                label={`Take back ${blockedBy.file_name}`}
                primary
              />
            </div>
          </div>
        ) : null}
        {preview ? <ImportChangeFigures preview={preview} takeBack={takeBack} /> : null}
        <div className="buttonRow">
          {preview ? (
            <ImportChangeButton
              runId={run.run_id}
              action={takeBack ? "take-back" : "bring-back"}
              label={verb}
              primary
            />
          ) : null}
          <Link className="ghostButton" href="/runs/changes">
            Cancel
          </Link>
        </div>
      </section>
    </AppShell>
  );
}
