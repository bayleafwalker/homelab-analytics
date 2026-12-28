import Link from "next/link";
import { redirect } from "next/navigation";

import { AppShell } from "@/components/app-shell";
import { MonthChanges } from "@/components/import-change-figures";
import { AnswerForm } from "@/components/own-accounts";
import { getCurrentUser, getOwnAccountPreview, getOwnAccounts } from "@/lib/backend";
import { roleOf } from "@/lib/role";

// What "yes" would change, shown before it is said.
export default async function ConfirmOwnAccountPage(props) {
  const searchParams = await props.searchParams;
  const user = await getCurrentUser();
  if (roleOf(user) === "reader") redirect("/review");
  const account = String(searchParams?.account || "");
  const { questions, failed } = await getOwnAccounts();
  if (failed) redirect("/review?own_error=preview");
  const question = questions.find(
    (item) =>
      item.run_id === searchParams?.run && String(item.row_number) === String(searchParams?.row)
  );
  if (!question || !question.accounts.some((option) => option.account_id === account)) {
    redirect("/review?own_error=gone");
  }
  const months = await getOwnAccountPreview(question.run_id, question.row_number, account);
  if (!months) redirect("/review?own_error=preview");
  return (
    <AppShell
      currentPath="/review"
      user={user}
      title={`Is the account ending ${question.ends} your ${account}?`}
      eyebrow="Your accounts"
      lede="Nothing is changed until you say yes. You can take it back."
    >
      <section className="panel section stack">
        {months.length ? (
          <>
            <p>These totals change:</p>
            <MonthChanges months={months} />
          </>
        ) : (
          <p>The totals stay the same.</p>
        )}
        <p className="muted">
          A payment whose money in is not in a file of {account} still counts as money out.
        </p>
        <div className="buttonRow">
          <AnswerForm
            question={question}
            accountId={account}
            label={`Yes, it is ${account}`}
            primary
          />
          <Link className="ghostButton" href="/review">
            Cancel
          </Link>
        </div>
      </section>
    </AppShell>
  );
}
