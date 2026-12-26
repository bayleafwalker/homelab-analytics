// Why a read of the calendar gave nothing.

/** "updating": the figures lag behind and a reload will have them. */
export function almanacFailure(status, body) {
  const code = body?.code ?? body?.detail?.code;
  return status === 503 && code === "calendar_updating" ? "updating" : "failed";
}
