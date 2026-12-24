// Pure row rules for /sources.

const DAY_MS = 1000 * 60 * 60 * 24;

export function stalenessLabel(landedAt, status, now = new Date()) {
  // landed_at is the latest run's timestamp even when that run was rejected,
  // so a failed upload must not read as a fresh source.
  if (status === "rejected" || status === "failed") {
    return { label: `Latest run ${status}`, color: "var(--warn)", indicator: "red" };
  }
  if (!landedAt) return { label: "Never loaded", color: "var(--warn)", indicator: "red" };
  const diffDays = (now - new Date(landedAt)) / DAY_MS;
  if (diffDays < 2) return { label: "Fresh", color: "var(--ok)", indicator: "green" };
  if (diffDays < 7) return { label: `${Math.floor(diffDays)}d ago`, color: "var(--accent-warm)", indicator: "yellow" };
  return { label: `${Math.floor(diffDays)}d ago — stale`, color: "var(--warn)", indicator: "red" };
}

// An upload is offered only when the source catalog positively lists the asset
// as active. `sourceAssets` is null when the catalog could not be read.
export function uploadAvailability(sourceAssetId, sourceAssets) {
  if (!Array.isArray(sourceAssets)) {
    return { available: false, reason: "Upload unavailable: the source catalog could not be read." };
  }
  const asset = sourceAssetId
    ? sourceAssets.find((record) => record?.source_asset_id === sourceAssetId)
    : null;
  if (!asset || asset.archived !== false) {
    return { available: false, reason: "Upload unavailable: not an active source in the catalog." };
  }
  if (asset.enabled !== true) {
    return { available: false, reason: "Upload unavailable: this source is disabled." };
  }
  return { available: true, reason: null };
}
