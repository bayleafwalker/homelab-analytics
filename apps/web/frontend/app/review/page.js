import { AppShell } from "@/components/app-shell";
import { AttentionPill, AttentionTitle } from "@/components/attention-items";
import { OwnAccountResult, OwnAccountSection, ownAccountError } from "@/components/own-accounts";
import {
  getAttentionItems,
  getCategoryDimension,
  getCurrentUser,
  getOwnAccounts,
  getRecentLargeTransactions,
  getTransactionAnomalies,
  getUpcomingFixedCosts,
} from "@/lib/backend";

export default async function ReviewPage({ searchParams }) {
  const user = await getCurrentUser();
  const [attentionItems, anomalies, largeTxs, upcomingCosts, categories, own] =
    await Promise.all([
      getAttentionItems(),
      getTransactionAnomalies(),
      getRecentLargeTransactions(),
      getUpcomingFixedCosts(),
      getCategoryDimension(),
      getOwnAccounts(),
    ]);
  const canAnswer = user.role !== "reader";
  const ownError = ownAccountError(searchParams?.own_error);

  const notice = searchParams?.notice;
  const error = searchParams?.error;

  const today = new Date();
  const daysAway = (dateStr) => {
    if (!dateStr) return null;
    const diff = new Date(dateStr) - today;
    return Math.ceil(diff / (1000 * 60 * 60 * 24));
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
      {searchParams?.own === "taken-back" && (
        <div className="successBanner">Taken back. The figures are as before your answer.</div>
      )}
      {searchParams?.own === "brought-back" && (
        <div className="successBanner">Brought back. Your answer counts again.</div>
      )}
      {searchParams?.later && (
        <div className="successBanner">The figures will follow in a moment.</div>
      )}

      <div className="stack">
        <OwnAccountResult
          answer={own.answers.find((item) => item.answer_id === searchParams?.answered)}
          canAnswer={canAnswer}
        />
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
            <div className="tableWrap">
              <table>
                <thead>
                  <tr>
                    <th>Priority</th>
                    <th>Type</th>
                    <th>Title</th>
                    <th>Domain</th>
                  </tr>
                </thead>
                <tbody>
                  {attentionItems.map((item, i) => (
                    <tr key={i}>
                      <td><AttentionPill severity={item.severity} /></td>
                      <td>{(item.item_type || "item").replaceAll("_", " ")}</td>
                      <td><AttentionTitle item={item} /></td>
                      <td className="muted">{item.source_domain}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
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
            <div className="tableWrap">
              <table>
                <thead>
                  <tr>
                    <th>Transaction ID</th>
                    <th>Counterparty</th>
                    <th>Amount</th>
                    <th>Type</th>
                    <th>Reason</th>
                    <th>Category</th>
                  </tr>
                </thead>
                <tbody>
                  {anomalies.map((row, i) => (
                    <tr key={i}>
                      <td className="muted" style={{ fontSize: "0.82rem" }}>{row.transaction_id}</td>
                      <td>{row.counterparty_name}</td>
                      <td>{row.amount}</td>
                      <td>{row.anomaly_type}</td>
                      <td>{row.anomaly_reason}</td>
                      <td>
                        <form action="/review/category-override" method="POST">
                          <input type="hidden" name="counterparty_name" value={row.counterparty_name} />
                          <select name="category">
                            <option value="">— assign category —</option>
                            {categories.map((c) => (
                              <option key={c.category_id} value={c.category_id}>{c.display_name}</option>
                            ))}
                          </select>
                          <button type="submit">Save</button>
                        </form>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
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
            <div className="tableWrap">
              <table>
                <thead>
                  <tr>
                    <th>Date</th>
                    <th>Counterparty</th>
                    <th>Amount</th>
                    <th>Direction</th>
                    <th>Description</th>
                    <th>Category</th>
                  </tr>
                </thead>
                <tbody>
                  {largeTxs.map((row, i) => (
                    <tr key={i}>
                      <td>{row.booked_at || row.booking_month}</td>
                      <td>{row.counterparty_name}</td>
                      <td>{row.amount}</td>
                      <td>{row.direction}</td>
                      <td className="muted">{row.description}</td>
                      <td>
                        <form action="/review/category-override" method="POST">
                          <input type="hidden" name="counterparty_name" value={row.counterparty_name} />
                          <select name="category">
                            <option value="">— assign category —</option>
                            {categories.map((c) => (
                              <option key={c.category_id} value={c.category_id}>{c.display_name}</option>
                            ))}
                          </select>
                          <button type="submit">Save</button>
                        </form>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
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
            <div className="tableWrap">
              <table>
                <thead>
                  <tr>
                    <th>Name</th>
                    <th>Provider</th>
                    <th>Amount</th>
                    <th>Expected Date</th>
                    <th>Days Away</th>
                  </tr>
                </thead>
                <tbody>
                  {upcomingCosts.map((row, i) => (
                    <tr key={i}>
                      <td>{row.contract_name}</td>
                      <td>{row.provider}</td>
                      <td>{row.expected_amount}</td>
                      <td>{row.expected_date}</td>
                      <td>{daysAway(row.expected_date) ?? "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </article>
      </div>
    </AppShell>
  );
}
