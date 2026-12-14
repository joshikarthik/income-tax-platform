import test from 'node:test';
import assert from 'node:assert/strict';
import {
  escapeHtml, renderComparison, renderTrace, renderWhatIf, whatIfSummary, renderReconciliation, yearLabel, renderGuide, renderSummary
} from '../../public/js/view.js';

const regime = (over) => ({
  regime: 'new',
  taxable_income_paise: 1_000_000,
  slab_tax_paise: 50_000,
  special_rate_tax_paise: 0,
  rebate_paise: 0,
  tax_after_rebate_paise: 50_000,
  cess_paise: 2_000,
  total_tax_paise: 52_000,
  taxes_paid_paise: 0,
  payable_paise: 52_000,
  refund_paise: 0,
  trace: [{ step: 'Total tax', rule: 'x', detail: 'Tax <b>plus</b> cess.', amount_paise: 52_000 }],
  ...over,
});
const reply = (over) => ({
  ok: true,
  cheaper: 'new',
  saving_paise: 1_000,
  new: regime({}),
  old: regime({ regime: 'old', total_tax_paise: 53_000 }),
  ...over,
});

test('escapeHtml neutralises markup', () => {
  assert.equal(escapeHtml('<img src=x onerror="a()">&'), '&lt;img src=x onerror=&quot;a()&quot;&gt;&amp;');
});

test('the comparison names the cheaper regime and the saving', () => {
  const html = renderComparison(reply({}));
  assert.match(html, /New regime is cheaper/);
  assert.match(html, /₹10\.00/);
  assert.match(html, /₹520\.00/);
});

test('a tie is described as a tie', () => {
  assert.match(renderComparison(reply({ cheaper: 'same', saving_paise: 0 })), /same tax/i);
});

test('a refund is labelled as a refund, not as negative tax', () => {
  const html = renderComparison(
    reply({ new: regime({ payable_paise: 0, refund_paise: 4_000, taxes_paid_paise: 56_000 }) }),
  );
  assert.match(html, /Refund/);
  assert.match(html, /₹40\.00/);
});

test('trace text from the engine is escaped before it reaches the page', () => {
  const html = renderTrace(regime({}));
  assert.ok(!html.includes('<b>plus</b>'));
  assert.match(html, /&lt;b&gt;plus&lt;\/b&gt;/);
});

test('what-if summary shows the change in total tax for each regime', () => {
  const base = reply({});
  const alt = reply({ old: regime({ regime: 'old', total_tax_paise: 43_000 }) });
  const s = whatIfSummary(base, alt);
  assert.equal(s.old_change_paise, -10_000);
  assert.equal(s.new_change_paise, 0);
});

test('what-if text says who pays less, in plain words', () => {
  const html = renderWhatIf({ old_change_paise: -10_000, new_change_paise: 0 }, 5_000_000);
  assert.match(html, /₹50,000\.00/);
  assert.match(html, /Old regime: you pay ₹100\.00 less/);
  assert.match(html, /New regime: no change/);
});

const flag = (over) => ({
  kind: 'amount_differs',
  tan: 'ZZZZ00001A',
  deductor: 'Example <Software> Ltd',
  section: '192',
  mine_paid_paise: 150_000_000,
  mine_tax_paise: 12_000_000,
  statement_paid_paise: 150_000_000,
  statement_tax_paise: 12_500_000,
  tax_difference_paise: -500_000,
  action: 'Compare with your certificate.',
  ...over,
});
const recon = (over) => ({
  ok: true,
  matched: 2,
  mine_tax_total_paise: 12_000_000,
  statement_tax_total_paise: 12_500_000,
  flags: [flag({})],
  ...over,
});

test('reconciliation shows each flag with both sides, the difference and the action', () => {
  const html = renderReconciliation(recon({}));
  assert.match(html, /Amount differs/);
  assert.match(html, /ZZZZ00001A/);
  assert.match(html, /₹1,20,000\.00/);
  assert.match(html, /₹1,25,000\.00/);
  assert.match(html, /₹5,000\.00/);
  assert.match(html, /Compare with your certificate\./);
  assert.match(html, /2 rows match/);
});

test('reconciliation escapes the deductor name from the file', () => {
  const html = renderReconciliation(recon({}));
  assert.ok(!html.includes('<Software>'));
  assert.match(html, /Example &lt;Software&gt; Ltd/);
});

test('each kind of flag has its own plain title', () => {
  const kinds = ['missing_in_records', 'missing_in_statement', 'amount_differs'];
  const titles = kinds.map((kind) => renderReconciliation(recon({ flags: [flag({ kind })] })));
  assert.match(titles[0], /Not in your records/);
  assert.match(titles[1], /Not in the statement/);
  assert.match(titles[2], /Amount differs/);
});

test('no flags says everything matches', () => {
  assert.match(renderReconciliation(recon({ flags: [], matched: 3 })), /Everything matches/);
});

test('year labels name the Act, and the assessment year only where there is one', () => {
  assert.equal(
    yearLabel({ year: '2025-26', law: 'Income-tax Act, 1961', assessmentYear: '2026-27' }),
    'FY 2025-26 (assessment year 2026-27), Income-tax Act, 1961',
  );
  assert.equal(
    yearLabel({ year: '2026-27', law: 'Income-tax Act, 2025', assessmentYear: null }),
    'Tax Year 2026-27, Income-tax Act, 2025',
  );
});

test('renderSummary shows money as rupees, text as text, and escapes everything', () => {
  const html = renderSummary({
    income_year: '2025-26', form: 'ITR-1', regime: 'new',
    warnings: ['Look <script>alert(1)</script>'],
    blocks: [{ id: 'income', title: 'Income <b>', lines: [
      { label: 'Salary', key: 'salary_gross', paise: 150_000_000, text: null },
      { label: 'Note', key: 'note', paise: null, text: 'Not <i>applicable</i>' },
    ] }],
  });
  assert.match(html, /Form to use: ITR-1/);
  assert.match(html, /₹15,00,000\.00/);
  assert.doesNotMatch(html, /<script>/);
  assert.doesNotMatch(html, /<i>/);
  assert.match(html, /Income &lt;b&gt;/);
});

test('renderSummary says so when no form fits', () => {
  const html = renderSummary({ income_year: '2025-26', form: null, regime: 'new', warnings: [], blocks: [] });
  assert.match(html, /No form from this tool fits/);
});

test('renderGuide shows notices first, numbers the steps, and escapes text', () => {
  const html = renderGuide({
    form: 'ITR-1', income_year: '2025-26', manual_link: 'https://example.org/m?a=1&b=2',
    manual_date_read: '2026-12-13', notices: ['Not tax advice.', 'You file.'],
    steps: [
      { title: 'Open <b>it</b>', screen: 'Home', instruction: 'Go.', check: 'Seen.', fields: [] },
      { title: 'Fill', screen: 'Income', instruction: 'Type.', check: 'Matches.',
        fields: [{ portal_label: 'Salary', key: 'salary_gross', value: 'Rs 1.00' }] },
    ],
  });
  assert.ok(html.indexOf('Not tax advice.') < html.indexOf('Step 1'));
  assert.match(html, /Step 2: Fill/);
  assert.match(html, /Open &lt;b&gt;it&lt;\/b&gt;/);
  assert.match(html, /a=1&amp;b=2/);
});

test('renderGuide explains when there is no guide', () => {
  assert.match(renderGuide(null), /no filing guide yet/);
});