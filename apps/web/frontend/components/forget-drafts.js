"use client";

import { useEffect } from "react";

import { forgetDrafts } from "@/lib/overlap-draft";

/** Drops kept choices about files that no longer wait. Without a list nothing is dropped. */
export function ForgetDrafts({ overlaps }) {
  const waiting = overlaps.failed ? null : overlaps.waiting.map((file) => file.run_id).join(" ");
  useEffect(() => {
    if (waiting !== null) forgetDrafts(waiting.split(" "));
  }, [waiting]);
  return null;
}
