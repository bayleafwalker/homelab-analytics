import { AppShell } from "@/components/app-shell";
import { AttentionPill, AttentionTitle } from "@/components/attention-items";
import {
  OwnAccountChanged,
  OwnAccountResult,
  OwnAccountSection,
  ownAccountError,
} from "@/components/own-accounts";
import { ForgetDrafts } from "@/components/forget-drafts";
import { OpenOverlaps } from "@/components/open-overlaps";
import { RecountNotice } from "@/components/recount-notice";
import { ResponsiveTable } from "@/components/responsive-table";
import {
  getAttentionItems,
  getCategoryDimension,
  getCurrentUser,
  getOpenOverlaps,
  getOwnAccounts,
  getRecentLargeTransactions,
  getRecounts,
  getTransactionAnomalies,
  getUpcomingFixedCosts,
} from "@/lib/backend";
import { roleOf } from "@/lib/role";

function CategoryForm({ row, categories }) {
  return (
    <form className="buttonRow" action="/review/category-override" method="POST">
      <input type="hidden" name="counterparty_name" value={row.counterparty_name} />
      <div className="field">
        <select name="category" aria-label={`Category for ${row.counterparty_name}`}>
          <option value="">— assign category —</option>
          {categories.map((c) => (
            <option key={c.category_id} value={c.category_id}>{c.display_name}</option>
          ))}
        </select>
      </div>
      <button className="ghostButton" type="submit">Save</button>
    </form>
  );
}

export default async function ReviewPage(props) {
  const searchParams = await props.searchParams;
  const user = await getCurrentUser();
  const [attentionItems, anomalies, largeTxs, upcomingCosts, categories, own, overlaps, recounts] =
    await Promise.all([
      getAttentionItems(),
      getTransactionAnomalies(),
      getRecentLargeTransactions(),
      getUpcomingFixedCosts(),
      getCategoryDimension(),
      getOwnAccounts(),
      getOpenOverlaps(),
      getRecounts(),
    ]);
  const canAnswer = roleOf(user) !== "reader";
  const ownError = ownAccountError(searchParams?.own_error);

  const notice = searchParams?.notice;
  const error = searchParams?.error;

  const today = new Date();
  const daysAway = (dateStr) => {
    if (!dateStr) return null;
    const diff = new Date(dateStr) - today;
    return Math.ceil(diff / (1000 * 60 * 60 * 24));
  };

  const category = {
    key: "category",
    header: "Category",
    hideLabel: true,
    cell: (row) => <CategoryForm row={row} categories={categories} />,
  };

  return (
    <AppShell
      currentPath="/review"
      user={user}
      title="Transaction Review"
      eyebrow="Review Queue"
      lede="Anomalies, large transactions, and upcoming fixed costs requiring attention."
    >
      {notice && <div className="successBanner">{notice}</div>}
      {error && <div className="errorBanner">{error}</div>}

      {ownError && <div className="errorBanner">{ownError}</div>}
      <OwnAccountChanged change={searchParams?.own} later={Boolean(searchParams?.later)} />
      {own.failed && (
        <div className="errorBanner" id="own-accounts">
          The questions about your own accounts couldn&apos;t be loaded. Reload the page to try again.
        </div>
      )}

      <div className="stack">
        <OwnAccountResult
          answer={own.answers.find((item) => item.answer_id === searchParams?.answered)}
          canAnswer={canAnswer}
          later={Boolean(searchParams?.later)}
        />
        <RecountNotice recounts={recounts} canAnswer={canAnswer} />
        <ForgetDrafts overlaps={overlaps} />
        <OpenOverlaps files={overlaps.files} waiting={overlaps.waiting} canAnswer={canAnswer} />
        <OwnAccountSection questions={own.questions} answers={own.answers} canAnswer={canAnswer} />
        <article className="panel section">
          <div className="sectionHeader">
            <div>
              <div className="eyebrow">Flagged</div>
              <h2>Attention items</h2>
            </div>
          </div>
          {attentionItems.length === 0 ? (
            <div className="empty">No attention items.</div>
          ) : (
            <ResponsiveTable
              label="Attention items"
              rows={attentionItems}
              columns={[
                { key: "title", header: "Title", primary: true, cell: (item) => <AttentionTitle item={item} /> },
                { key: "severity", header: "Priority", cell: (item) => <AttentionPill severity={item.severity} /> },
                { key: "type", header: "Type", cell: (item) => (item.item_type || "item").replaceAll("_", " ") },
                { key: "source_domain", header: "Domain" },
              ]}
            />
          )}
        </article>

        <article className="panel section">
          <div className="sectionHeader">
            <div>
              <div className="eyebrow">Analysis</div>
              <h2>Transaction anomalies</h2>
            </div>
          </div>
          {anomalies.length === 0 ? (
            <div className="empty">No anomalies detected.</div>
          ) : (
            <ResponsiveTable
              label="Transaction anomalies"
              rows={anomalies}
              columns={[
                { key: "counterparty_name", header: "Counterparty", primary: true },
                { key: "amount", header: "Amount", align: "end" },
                { key: "anomaly_type", header: "Type" },
                { key: "anomaly_reason", header: "Reason" },
                {
                  key: "transaction_id",
                  header: "Transaction ID",
                  cell: (row) => <span className="muted">{row.transaction_id}</span>,
                },
                category,
              ]}
            />
          )}
        </article>

        <article className="panel section">
          <div className="sectionHeader">
            <div>
              <div className="eyebrow">Transactions</div>
              <h2>Large transactions</h2>
            </div>
          </div>
          {largeTxs.length === 0 ? (
            <div className="empty">No large transactions in recent months.</div>
          ) : (
            <ResponsiveTable
              label="Large transactions"
              rows={largeTxs}
              columns={[
                { key: "counterparty_name", header: "Counterparty", primary: true },
                { key: "date", header: "Date", cell: (row) => row.booked_at || row.booking_month },
                { key: "amount", header: "Amount", align: "end" },
                { key: "direction", header: "Direction" },
                { key: "description", header: "Description" },
                category,
              ]}
            />
          )}
        </article>

        <article className="panel section">
          <div className="sectionHeader">
            <div>
              <div className="eyebrow">Fixed Costs</div>
              <h2>Upcoming fixed costs</h2>
            </div>
          </div>
          {upcomingCosts.length === 0 ? (
            <div className="empty">No upcoming fixed costs.</div>
          ) : (
            <ResponsiveTable
              label="Upcoming fixed costs"
              rows={upcomingCosts}
              columns={[
                { key: "contract_name", header: "Name", primary: true },
                { key: "provider", header: "Provider" },
                { key: "expected_amount", header: "Amount", align: "end" },
                { key: "expected_date", header: "Expected Date" },
                { key: "days", header: "Days Away", align: "end", cell: (row) => daysAway(row.expected_date) },
              ]}
            />
          )}
        </article>
      </div>
    </AppShell>
  );
}
