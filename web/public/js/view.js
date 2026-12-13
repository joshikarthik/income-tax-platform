// Turns engine answers into HTML text. Pure functions: no page access, so they are testable.

import { formatInr } from './money.js';

/** Make text safe to put inside HTML: <, >, &, quotes can no longer start markup. */
export function escapeHtml(text) {
  return String(text)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
}

const REGIME_NAMES = { new: 'New regime', old: 'Old regime' };

function headline(reply) {
  if (reply.cheaper === 'same') return 'Both regimes give the same tax.';
  return `${REGIME_NAMES[reply.cheaper]} is cheaper. You save ${formatInr(reply.saving_paise)}.`;
}

function balanceCell(r) {
  return r.refund_paise > 0
    ? `Refund ${formatInr(r.refund_paise)}`
    : `Payable ${formatInr(r.payable_paise)}`;
}

const ROWS = [
  ['Taxable income', (r) => formatInr(r.taxable_income_paise)],
  ['Tax on slabs', (r) => formatInr(r.slab_tax_paise)],
  ['Tax on share gains', (r) => formatInr(r.special_rate_tax_paise)],
  ['Rebate (section 87A)', (r) => formatInr(r.rebate_paise)],
  ['Cess (4%)', (r) => formatInr(r.cess_paise)],
  ['Total tax', (r) => formatInr(r.total_tax_paise), true],
  ['Already paid (TDS + advance tax)', (r) => formatInr(r.taxes_paid_paise)],
  ['Balance', balanceCell, true],
];

export function renderComparison(reply) {
  const body = ROWS.map(([label, cell, strong]) => {
    const tag = strong ? 'th' : 'td';
    return `<tr><th scope="row">${escapeHtml(label)}</th>` +
      `<${tag}>${escapeHtml(cell(reply.new))}</${tag}>` +
      `<${tag}>${escapeHtml(cell(reply.old))}</${tag}></tr>`;
  }).join('');
  return `<p class="verdict" role="status">${escapeHtml(headline(reply))}</p>` +
    '<table class="results"><caption class="visually-hidden">Tax under each regime</caption>' +
    '<thead><tr><th scope="col">Item</th><th scope="col">New regime</th>' +
    `<th scope="col">Old regime</th></tr></thead><tbody>${body}</tbody></table>`;
}

export function renderTrace(regimeResult) {
  const items = regimeResult.trace.map((s) =>
    `<li><strong>${escapeHtml(s.step)}: ${escapeHtml(formatInr(s.amount_paise))}</strong>` +
    `<span class="detail">${escapeHtml(s.detail)}</span>` +
    `<code class="rule">${escapeHtml(s.rule)}</code></li>`).join('');
  return `<ol class="trace">${items}</ol>`;
}

/** How much total tax changes in each regime between two answers (negative = you pay less). */
export function whatIfSummary(base, alternative) {
  return {
    new_change_paise: alternative.new.total_tax_paise - base.new.total_tax_paise,
    old_change_paise: alternative.old.total_tax_paise - base.old.total_tax_paise,
  };
}

function changeText(name, change) {
  if (change === 0) return `${name}: no change.`;
  const amount = formatInr(Math.abs(change));
  return change < 0 ? `${name}: you pay ${amount} less.` : `${name}: you pay ${amount} more.`;
}

export function renderWhatIf(summary, extraPaise) {
  return `<p>If you invest another ${escapeHtml(formatInr(extraPaise))} under section 80C:</p>` +
    `<ul><li>${escapeHtml(changeText('Old regime', summary.old_change_paise))}</li>` +
    `<li>${escapeHtml(changeText('New regime', summary.new_change_paise))}</li></ul>`;
}

export function yearLabel({ year, law, assessmentYear }) {
  return assessmentYear
    ? `FY ${year} (assessment year ${assessmentYear}), ${law}`
    : `Tax Year ${year}, ${law}`;
}

const FLAG_TITLES = {
  missing_in_records: 'Not in your records',
  missing_in_statement: 'Not in the statement',
  amount_differs: 'Amount differs',
};

function renderFlag(f) {
  const title = FLAG_TITLES[f.kind] ?? f.kind;
  return '<li class="flag">' +
    `<h3>${escapeHtml(title)}: ${escapeHtml(f.deductor || 'Unnamed deductor')}</h3>` +
    `<p class="muted">TAN ${escapeHtml(f.tan)}, section ${escapeHtml(f.section)}</p>` +
    '<table class="results"><thead><tr><th scope="col">Tax deducted</th>' +
    '<th scope="col">Your records</th><th scope="col">Statement</th></tr></thead><tbody>' +
    `<tr><th scope="row">Amount paid or credited</th><td>${escapeHtml(formatInr(f.mine_paid_paise))}</td>` +
    `<td>${escapeHtml(formatInr(f.statement_paid_paise))}</td></tr>` +
    `<tr><th scope="row">Tax deducted</th><td>${escapeHtml(formatInr(f.mine_tax_paise))}</td>` +
    `<td>${escapeHtml(formatInr(f.statement_tax_paise))}</td></tr></tbody></table>` +
    `<p>Difference in tax: <strong>${escapeHtml(formatInr(Math.abs(f.tax_difference_paise)))}</strong></p>` +
    `<p class="action"><strong>What to do:</strong> ${escapeHtml(f.action)}</p></li>`;
}

export function renderReconciliation(reply) {
  const summary = `<p>${reply.matched} rows match. Tax deducted in your records: ` +
    `${escapeHtml(formatInr(reply.mine_tax_total_paise))}. In the statement: ` +
    `${escapeHtml(formatInr(reply.statement_tax_total_paise))}.</p>`;
  if (reply.flags.length === 0) {
    return `<p class="verdict" role="status">Everything matches.</p>${summary}`;
  }
  const count = reply.flags.length;
  return `<p class="verdict" role="status">${count} ${count === 1 ? 'thing needs' : 'things need'} ` +
    `your attention.</p>${summary}<ul class="flags">${reply.flags.map(renderFlag).join('')}</ul>`;
}