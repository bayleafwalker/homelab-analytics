/**
 * The repayment months of each loan: the latest first, then those to come. A
 * schedule runs for decades, and a long table shows only its first rows.
 *
 * @template {{ loan_id: string, loan_name: string, repayment_month: string }} Row
 * @param {Row[]} rows
 * @param {string} thisMonth for example "2026-12"
 * @returns {{ loanId: string, name: string, rows: Row[] }[]}
 */
export function varianceByLoan(rows, thisMonth) {
  /** @type {Map<string, Row[]>} */
  const loans = new Map();
  for (const row of rows) loans.set(row.loan_id, [...(loans.get(row.loan_id) || []), row]);
  return [...loans].map(([loanId, all]) => {
    const months = [...all].sort((a, b) => a.repayment_month.localeCompare(b.repayment_month));
    const past = months.filter((row) => row.repayment_month <= thisMonth);
    const coming = months.filter((row) => row.repayment_month > thisMonth);
    return { loanId, name: all[0]?.loan_name || loanId, rows: [...past.reverse(), ...coming] };
  });
}
