// Browser-side upload workflow for one source asset, shared by the guided
// wizard (requestDryRun) and the row upload on /sources (the controller).
// Everything goes through the same /upload/* route handlers the upload page
// posts to, so auth, role gates and CSRF stay in one place.

export const CONFIGURED_UPLOAD_PATH = "/upload/configured-csv";

const UNKNOWN_OUTCOME_MESSAGE =
  "The upload could not be confirmed. The file may or may not have been ingested; check run history before uploading it again.";

const DEFAULT_MESSAGES = {
  landed: "The file landed.",
  empty: "The file has no data rows.",
  rejected: "The file was rejected. Nothing was added to reporting.",
  held: "This file shares bookings with others. Nothing is imported until you have looked at them.",
  duplicate: "This file was already ingested, so it was not loaded again.",
  refused: "The API refused the upload. Nothing was ingested.",
  unconfirmed: UNKNOWN_OUTCOME_MESSAGE
};

export async function requestDryRun({ file, uploadPath, sourceAssetId = "", fetchImpl = fetch }) {
  const formData = new FormData();
  formData.set("file", file);
  formData.set("upload_path", uploadPath);
  if (sourceAssetId) {
    formData.set("source_asset_id", sourceAssetId);
  }
  const response = await fetchImpl("/upload/dry-run", { method: "POST", body: formData });
  let payload = null;
  try {
    payload = await response.json();
  } catch {
    payload = null;
  }
  if (!response.ok) {
    throw new Error(payload?.error || "Dry-run preview failed.");
  }
  if (!payload?.preview) {
    throw new Error("Dry-run preview did not return any data.");
  }
  return payload.preview;
}

// Whatever comes back, the caller gets a known outcome and a message to show.
// Only a response that names its run counts as landed.
export function normalizeUploadOutcome(payload) {
  const known = typeof payload?.outcome === "string" && Object.hasOwn(DEFAULT_MESSAGES, payload.outcome);
  const runId = payload?.run?.run_id;
  const run = typeof runId === "string" && runId.trim() ? payload.run : null;
  const outcome = known && ((payload.outcome !== "landed" && payload.outcome !== "empty") || run) ? payload.outcome : "unconfirmed";
  const message =
    outcome === payload?.outcome && typeof payload.message === "string" ? payload.message.trim() : "";
  return {
    outcome,
    message: message || DEFAULT_MESSAGES[outcome],
    detail: typeof payload?.detail === "string" ? payload.detail : null,
    qualification: typeof payload?.qualification === "string" ? payload.qualification : null,
    run,
    issues: Array.isArray(payload?.issues) ? payload.issues : [],
    blocked_by_run_id:
      typeof payload?.blocked_by_run_id === "string" ? payload.blocked_by_run_id : null,
    blocked_reason: ["unreadable", "needs_answers"].includes(payload?.blocked_reason)
      ? payload.blocked_reason
      : null
  };
}

export async function submitUpload({ file, uploadPath, sourceAssetId, sourceName, fetchImpl = fetch }) {
  const formData = new FormData();
  formData.set("file", file);
  formData.set("source_asset_id", sourceAssetId);
  formData.set("source_name", sourceName);
  try {
    const response = await fetchImpl(uploadPath, {
      method: "POST",
      headers: { accept: "application/json" },
      body: formData
    });
    return normalizeUploadOutcome(await response.json());
  } catch {
    // The request may have reached the API before the connection failed.
    return normalizeUploadOutcome(null);
  }
}

const INITIAL_STATE = {
  phase: "idle", // idle | previewing | ready | submitting
  file: null,
  sourceName: "manual-upload",
  preview: null,
  error: "",
  outcome: null,
  // The row's latest run when the upload was sent.
  baselineRunId: null,
  // The page render on screen when the last refresh was requested. The row has
  // been re-read once it is rendered with any other id.
  awaitedRender: null,
  // An unconfirmed upload blocks another one until the operator has looked.
  needsHistoryCheck: false,
  isOpen: false,
  // Remounts the file input, which cannot be cleared any other way.
  fileInputKey: 0
};

// Holds the preview -> confirm sequence. Rules it enforces:
// - a preview belongs to exactly the file that was previewed;
// - a preview authorises one submission, then it is spent;
// - retrying a preview never ingests, and nothing overlaps a submission.
export function createSourceUploadController({ sourceAssetId, fetchImpl }) {
  let state = INITIAL_STATE;
  let previewRequest = 0;
  let currentRender = null;
  let returnToRow = false;
  const listeners = new Set();

  function set(patch) {
    state = { ...state, ...patch };
    listeners.forEach((listener) => listener());
  }

  function canPreview() {
    return Boolean(
      state.file && state.sourceName.trim() && state.phase !== "submitting" && state.phase !== "previewing"
    );
  }

  function canConfirm() {
    return Boolean(
      state.phase === "ready" &&
        state.preview?.ready === true &&
        state.sourceName.trim() &&
        !state.needsHistoryCheck
    );
  }

  return {
    getState: () => state,
    subscribe(listener) {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },
    canPreview,
    canConfirm,
    selectFile(file) {
      if (state.phase === "submitting") return;
      previewRequest += 1;
      set({ phase: "idle", file: file || null, preview: null, error: "" });
    },
    setSourceName(sourceName) {
      if (state.phase === "submitting") return;
      set({ sourceName });
    },
    async preview() {
      if (!canPreview()) return;
      const request = (previewRequest += 1);
      set({ phase: "previewing", preview: null, error: "" });
      try {
        const preview = await requestDryRun({
          file: state.file,
          uploadPath: CONFIGURED_UPLOAD_PATH,
          sourceAssetId,
          fetchImpl
        });
        if (request !== previewRequest) return;
        if (preview.ready && preview.target?.source_asset_id !== sourceAssetId) {
          throw new Error("The preview was made for a different source. Run it again.");
        }
        set({ phase: "ready", preview });
      } catch (error) {
        if (request !== previewRequest) return;
        set({
          phase: "idle",
          error: (error instanceof Error && error.message) || "Dry-run preview failed."
        });
      }
    },
    async confirm({ latestRunId = null } = {}) {
      if (!canConfirm()) return null;
      const { file, sourceName } = state;
      set({
        phase: "submitting",
        error: "",
        outcome: null,
        baselineRunId: latestRunId
      });
      const outcome = await submitUpload({
        file,
        uploadPath: CONFIGURED_UPLOAD_PATH,
        sourceAssetId,
        sourceName: sourceName.trim(),
        fetchImpl
      });
      returnToRow = outcome.outcome !== "refused";
      set({
        phase: "idle",
        file: null,
        fileInputKey: state.fileInputKey + 1,
        preview: null,
        outcome,
        awaitedRender: currentRender,
        isOpen: state.isOpen && outcome.outcome !== "landed",
        needsHistoryCheck: outcome.outcome === "unconfirmed"
      });
      return outcome;
    },
    setOpen(isOpen) {
      if (isOpen !== state.isOpen) set({ isOpen });
    },
    // The row reports which page render it belongs to.
    rendered(renderId) {
      currentRender = renderId;
    },
    awaitRefresh() {
      returnToRow = true;
      set({ awaitedRender: currentRender });
    },
    // True once per refresh, when the re-read row should take the view back.
    takeReturnToRow() {
      const due = returnToRow && currentRender !== state.awaitedRender;
      if (due) returnToRow = false;
      return due;
    },
    // The operator left the page. Keep only what still matters on return.
    leave() {
      if (state.phase === "submitting" || state.needsHistoryCheck) {
        set({ isOpen: false });
      } else {
        previewRequest += 1;
        set({ ...INITIAL_STATE, fileInputKey: state.fileInputKey + 1 });
      }
    },
    acknowledgeHistory() {
      set({ needsHistoryCheck: false });
    }
  };
}

// One controller per source for the life of the document. router.refresh()
// remounts the page under the root loading.js, so state kept in the row would
// be lost at the very moment the refreshed row arrives.
const controllers = new Map();

export function sourceUploadController(sourceAssetId, options = {}) {
  if (typeof window === "undefined") {
    return createSourceUploadController({ sourceAssetId, ...options });
  }
  if (!controllers.has(sourceAssetId)) {
    controllers.set(sourceAssetId, createSourceUploadController({ sourceAssetId, ...options }));
  }
  return controllers.get(sourceAssetId);
}

const NOT_CURRENT = {
  overdue: "overdue",
  missing_period: "missing a period",
  parse_failed: "failing to parse"
};

// Compares an outcome with the row as the server now reports it. The outcome
// alone never claims that history or freshness moved.
export function describeRowUpdate({ outcome, awaitedRender, baselineRunId, row }) {
  if (!outcome || outcome.outcome === "refused") return null;
  if (row.renderId === awaitedRender) return { state: "checking", message: "Refreshing this row…" };
  if (!outcome.run) {
    return {
      state: "mismatch",
      message:
        row.latestRunId !== baselineRunId
          ? "Run history now shows a newer run for this source. Open it before uploading again."
          : "Run history shows no new run for this source so far."
    };
  }
  if (row.latestRunId !== outcome.run.run_id) {
    return {
      state: "mismatch",
      message: "Run history for this source does not show this upload as its latest run yet."
    };
  }
  const late = outcome.outcome === "landed" ? NOT_CURRENT[row.freshnessState] : null;
  if (late) {
    const covered = row.coveredThrough ? ` Covered through ${row.coveredThrough}.` : "";
    return { state: "confirmed", message: `Row updated, but the source is still ${late}.${covered}` };
  }
  return { state: "confirmed", message: "Row updated from run history." };
}
