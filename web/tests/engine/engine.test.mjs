import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { loadPyodide } from 'pyodide';
import { startEngine } from '../../public/js/engine.js';

// Needs `npm run build` first, because it uses the built wheel and rules.json.
const wheelBytes = readFileSync(new URL('../../public/engine/taxengine.whl', import.meta.url));
const rulebookJson = readFileSync(new URL('../../public/rules.json', import.meta.url), 'utf8');
const filingJson = readFileSync(new URL('../../public/filing.json', import.meta.url), 'utf8');
const engine = await startEngine({ loadPyodide, wheelBytes, rulebookJson, filingJson });
const RECON = new URL('../../../data/synthetic/reconciliation/', import.meta.url);

test('scenario S01 through Pyodide: 15 lakh salary', () => {
  const reply = engine.calculate({ salary_gross_paise: 150_000_000 }, '2025-26');
  assert.equal(reply.ok, true);
  assert.equal(reply.new.regime, 'new');
  assert.ok(reply.new.total_tax_paise > 0);
  assert.equal(reply.new.trace.at(-1).step, 'Balance');
});

test('the browser gets the same numbers as native Python for a mixed case', () => {
  // 10725000 and 26715000 were produced by the native Python engine for this same input.
  const reply = engine.calculate({ salary_gross_paise: 150_000_000, ltcg_equity_paise: 20_000_000 }, '2025-26');
  assert.equal(reply.new.total_tax_paise, 10_725_000);
  assert.equal(reply.old.total_tax_paise, 26_715_000);
});

test('problems come back as { ok: false, error } instead of crashing', () => {
  const reply = engine.calculate({ salary_gross_paise: 1.5 }, '2025-26');
  assert.equal(reply.ok, false);
  assert.match(reply.error, /whole number of paise/);
});

test('the engine lists the years it has rules for, with the Act of each', () => {
  const years = engine.years();
  assert.deepEqual(years.map((y) => y.year), ['2025-26', '2026-27']);
  assert.equal(years[0].law, 'Income-tax Act, 1961');
  assert.equal(years[0].assessmentYear, '2026-27');
  assert.equal(years[1].law, 'Income-tax Act, 2025');
  assert.equal(years[1].assessmentYear, null);
});

test('an unknown year is a message, not a crash', () => {
  const reply = engine.calculate({ salary_gross_paise: 100 }, '2030-31');
  assert.equal(reply.ok, false);
  assert.match(reply.error, /2030-31/);
});

test('reconciliation through Pyodide finds one flag of each kind in the problem fixture', () => {
  const mine = readFileSync(new URL('records-with-problems.csv', RECON), 'utf8');
  const statement = readFileSync(new URL('statement-clean.csv', RECON), 'utf8');
  const reply = engine.reconcile(mine, statement);
  assert.equal(reply.ok, true);
  assert.deepEqual(reply.flags.map((f) => f.kind).sort(),
    ['amount_differs', 'missing_in_records', 'missing_in_statement']);
});

test('the filing questions come from the filing rules, without repeats', () => {
  const keys = engine.questions('2025-26').map((q) => q.key);
  assert.ok(keys.length > 0);
  assert.equal(new Set(keys).size, keys.length);
  assert.deepEqual(engine.questions('1999-00'), []);
});

test('summary through Pyodide: nine blocks, and a guide when a form fits', () => {
  const answers = Object.fromEntries(engine.questions('2025-26').map((q) => [q.key, false]));
  const reply = engine.summary({ salary_gross_paise: 150_000_000 }, '2025-26', answers, null);
  assert.equal(reply.ok, true);
  assert.equal(reply.summary.blocks.length, 9);
  assert.ok(reply.guide);
  assert.ok(reply.guide.steps.length > 0);
});

test('summary without answers gives no form, no guide', () => {
  const reply = engine.summary({ salary_gross_paise: 150_000_000 }, '2025-26', {}, null);
  assert.equal(reply.ok, true);
  assert.equal(reply.summary.form, null);
  assert.equal(reply.guide, null);
});

test('summary for an unknown year is reported, not thrown', () => {
  const reply = engine.summary({}, '1999-00', {}, null);
  assert.equal(reply.ok, false);
  assert.match(reply.error, /no rules for 1999-00/);
});