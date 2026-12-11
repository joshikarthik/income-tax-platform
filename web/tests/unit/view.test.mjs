import test from 'node:test';
import assert from 'node:assert/strict';
import {
  escapeHtml, renderComparison, renderTrace, renderWhatIf, whatIfSummary,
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