"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import React, { useEffect, useId, useLayoutEffect, useRef, useState, useSyncExternalStore } from "react";
import { createPortal } from "react-dom";

import { DryRunPreview } from "@/components/dry-run-preview";
import { describeRowUpdate, sourceUploadController } from "@/lib/source-upload";

function UploadOutcome({ outcome, rowUpdate, onRefresh }) {
  const bannerClass = {
    landed: "successBanner",
    empty: "warnText",
    held: "warnText",
  }[outcome.outcome] || "errorBanner sourceUploadBanner";
  return (
    <div className="stack compactStack">
      <div className={bannerClass}>{outcome.message}</div>
      {outcome.qualification ? <div className="warnText">{outcome.qualification}</div> : null}
      {outcome.detail && !outcome.message.includes(outcome.detail) ? (
        <div className="muted">{outcome.detail}</div>
      ) : null}
      {outcome.issues.length > 0 && outcome.outcome !== "held" ? (
        <ul className="sourceUploadIssues">
          {outcome.issues.map((issue, index) => (
            <li key={`${issue.code}-${index}`}>
              {issue.message}
              {issue.column ? ` (column ${issue.column})` : ""}
              {issue.row_number ? ` (row ${issue.row_number})` : ""}
            </li>
          ))}
        </ul>
      ) : null}
      {outcome.run ? (
        <Link
          className="inlineLink"
          href={`/runs/${outcome.run.run_id}${outcome.outcome === "held" ? "/overlap" : ""}`}
        >
          {outcome.outcome === "held" ? "Look at the shared bookings" : "Open this upload's run"}
        </Link>
      ) : null}
      {outcome.blocked_by_run_id ? (
        <Link className="inlineLink" href={`/runs/${outcome.blocked_by_run_id}`}>
          {outcome.blocked_reason === "unreadable"
            ? "Open the import whose stored file can't be read"
            : "Open the import in the way, to take it back"}
        </Link>
      ) : null}
      {rowUpdate ? <div className="muted">{rowUpdate.message}</div> : null}
      {rowUpdate?.state === "mismatch" ? (
        <button className="ghostButton" type="button" onClick={onRefresh}>
          Refresh row
        </button>
      ) : null}
    </div>
  );
}

// Rendered on document.body, not in the row: a refresh can re-sort the table,
// and moving an open dialog in the DOM silently ends its modal state.
export function SourceUploadDialog({ controller, sourceLabel, result, onConfirm, onClosed }) {
  const state = useSyncExternalStore(controller.subscribe, controller.getState, controller.getState);
  const dialogRef = useRef(null);
  const onClosedRef = useRef(onClosed);
  const baseId = useId();
  const { phase, preview } = state;
  const submitting = phase === "submitting";

  // Close before the element leaves the document, so focus goes back natively.
  useLayoutEffect(() => {
    const dialog = dialogRef.current;
    dialog.showModal();
    return () => dialog.close();
  }, []);
  useEffect(() => {
    onClosedRef.current = onClosed;
  }, [onClosed]);
  useEffect(() => () => onClosedRef.current?.(), []);

  return (
    <dialog
      ref={dialogRef}
      className="sourceUploadDialog"
      aria-labelledby={`${baseId}-title`}
      onCancel={(event) => {
        if (submitting) event.preventDefault();
      }}
      onClose={(event) => {
        // A dialog that was rebuilt also reports its old element closing.
        if (event.currentTarget.isConnected) controller.setOpen(false);
      }}
    >
      <form
        className="stack compactStack"
        onSubmit={(event) => {
          event.preventDefault();
          controller.preview();
        }}
      >
        <div>
          <div className="eyebrow">Upload for this source</div>
          <h2 id={`${baseId}-title`}>{sourceLabel}</h2>
        </div>
        <div className="muted">
          The file is read with this source&apos;s own column mapping. Preview it first; nothing is
          ingested until you confirm.
        </div>
        <div className="field">
          <label htmlFor={`${baseId}-file`}>File (CSV, XLSX or JSON)</label>
          <input
            key={state.fileInputKey}
            id={`${baseId}-file`}
            type="file"
            accept=".csv,.xlsx,.json,text/csv,application/json"
            disabled={submitting}
            onChange={(event) => controller.selectFile(event.target.files?.[0])}
          />
          {state.file ? <div className="muted">Selected: {state.file.name}</div> : null}
        </div>
        <div className="field">
          <label htmlFor={`${baseId}-source-name`}>Source name</label>
          <input
            id={`${baseId}-source-name`}
            type="text"
            value={state.sourceName}
            disabled={submitting}
            onChange={(event) => controller.setSourceName(event.target.value)}
            required
          />
        </div>

        <div role="status">
          {phase === "previewing" ? <div className="muted">Running validation dry-run…</div> : null}
          {submitting ? <div className="muted">Uploading…</div> : null}
          {state.error ? <div className="errorBanner sourceUploadBanner">{state.error}</div> : null}
          {preview ? null : result}
        </div>

        {preview ? (
          <DryRunPreview preview={preview}>
            <div className="muted uploadWizardDecision">
              {preview.ready
                ? "Confirm to ingest exactly this file."
                : "Fix the issues in the file, then choose it again. It cannot be uploaded as it is."}
            </div>
          </DryRunPreview>
        ) : null}

        {state.needsHistoryCheck ? (
          <div className="stack compactStack">
            <Link className="inlineLink" href="/runs" target="_blank">
              Open run history in a new tab
            </Link>
            <button className="ghostButton" type="button" onClick={controller.acknowledgeHistory}>
              I checked history, allow another upload
            </button>
          </div>
        ) : null}

        <div className="uploadWizardActionButtons">
          <button className={preview ? "ghostButton" : "primaryButton"} type="submit" disabled={!controller.canPreview()}>
            {preview ? "Run preview again" : "Preview file"}
          </button>
          {preview ? (
            <button className="primaryButton" type="button" disabled={!controller.canConfirm()} onClick={onConfirm}>
              Confirm upload
            </button>
          ) : null}
          <button className="ghostButton" type="button" disabled={submitting} onClick={() => controller.setOpen(false)}>
            Close
          </button>
        </div>
        <Link className="inlineLink" href="/upload">
          File in another format? Use the full upload page
        </Link>
      </form>
    </dialog>
  );
}

// Opens the same row's upload from elsewhere on the page.
export function SourceUploadButton({ sourceAssetId, sourceLabel }) {
  return (
    <button
      className="ghostButton"
      type="button"
      aria-haspopup="dialog"
      aria-label={`Upload for ${sourceLabel}`}
      onClick={() => sourceUploadController(sourceAssetId).setOpen(true)}
    >
      Upload
    </button>
  );
}

// Upload for one source asset, in place on /sources. The row's own cells stay
// server-rendered: after an upload the route is refreshed and this component
// only compares the result with the props it is handed, so it holds no copy of
// the run or date that could go out of step. `renderId` is new for every
// server render of the page.
export function SourceRowUpload({ sourceAssetId, sourceLabel, renderId, latestRunId, freshnessState, coveredThrough }) {
  const router = useRouter();
  const [controller] = useState(() => sourceUploadController(sourceAssetId));
  const state = useSyncExternalStore(controller.subscribe, controller.getState, controller.getState);
  const triggerRef = useRef(null);
  const baseId = useId();

  const { outcome, isOpen } = state;
  const submitting = state.phase === "submitting";
  const rowUpdate = describeRowUpdate({
    outcome,
    awaitedRender: state.awaitedRender,
    baselineRunId: state.baselineRunId,
    row: { renderId, latestRunId, freshnessState, coveredThrough }
  });

  function refreshRow() {
    controller.awaitRefresh();
    router.refresh();
  }

  async function confirm() {
    const result = await controller.confirm({ latestRunId });
    if (result && result.outcome !== "refused") router.refresh();
  }

  // A refresh rebuilds and can re-sort the table, which drops focus and moves
  // the row. Bring the operator back to the row they were working on.
  useEffect(() => {
    controller.rendered(renderId);
    if (controller.takeReturnToRow() && !controller.getState().isOpen) triggerRef.current?.focus();
  }, [controller, renderId]);

  useEffect(() => {
    const { pathname } = window.location;
    return () => {
      if (window.location.pathname !== pathname) controller.leave();
    };
  }, [controller]);

  const result = outcome ? (
    <UploadOutcome outcome={outcome} rowUpdate={rowUpdate} onRefresh={refreshRow} />
  ) : null;

  return (
    <div className="sourceRowUpload">
      <button
        ref={triggerRef}
        className="ghostButton"
        type="button"
        aria-haspopup="dialog"
        aria-label={`Upload file for ${sourceLabel}`}
        aria-describedby={`${baseId}-result`}
        onClick={() => controller.setOpen(true)}
      >
        Upload file
      </button>
      <div role="status" id={`${baseId}-result`}>{isOpen ? null : submitting ? "Uploading…" : result}</div>
      {isOpen
        ? createPortal(
            <SourceUploadDialog
              controller={controller}
              sourceLabel={sourceLabel}
              result={result}
              onConfirm={confirm}
              onClosed={() => {
                if (document.activeElement === document.body) triggerRef.current?.focus();
              }}
            />,
            document.body
          )
        : null}
    </div>
  );
}
