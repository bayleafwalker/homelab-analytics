import Link from "next/link";
import { notFound } from "next/navigation";

import { AppShell } from "@/components/app-shell";
import { AttentionRecordView } from "@/components/attention-record-view";
import { ATTENTION_KINDS, isAttentionKind } from "@/lib/attention";
import { getAttentionRecord, getCurrentUser } from "@/lib/backend";

// One attention item's source record in the current report.
export default async function AttentionRecordPage(props) {
  const searchParams = await props.searchParams;
  const params = await props.params;
  const { kind } = params;
  if (!isAttentionKind(kind)) notFound();
  const user = await getCurrentUser();
  const record = await getAttentionRecord(kind, searchParams?.id);

  return (
    <AppShell
      currentPath="/review"
      user={user}
      title={ATTENTION_KINDS[kind].label}
      eyebrow="Review Queue"
      lede="What the current report published about this item."
    >
      <div className="stack">
        <div><Link className="inlineLink" href="/review">← Review queue</Link></div>
        <AttentionRecordView kind={kind} record={record} />
      </div>
    </AppShell>
  );
}
