import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { loadPyodide } from 'pyodide';
import { startEngine } from '../../public/js/engine.js';

// Needs `npm run build` first, because it uses the built wheel and rules.json.
const wheelBytes = readFileSync(new URL('../../public/engine/taxengine.whl', import.meta.url));
const rulesJson = readFileSync(new URL('../../public/rules.json', import.meta.url), 'utf8');
const engine = await startEngine({ loadPyodide, wheelBytes, rulesJson });

test('scenario S01 through Pyodide: 15 lakh salary', () => {
  const reply = engine.calculate({ salary_gross_paise: 150_000_000 });
  assert.equal(reply.ok, true);
  assert.equal(reply.new.regime, 'new');
  assert.ok(reply.new.total_tax_paise > 0);
  assert.equal(reply.new.trace.at(-1).step, 'Balance');
});

test('the browser gets the same numbers as native Python for a mixed case', () => {
  // 10725000 and 26715000 were produced by the native Python engine for this same input.
  const reply = engine.calculate({ salary_gross_paise: 150_000_000, ltcg_equity_paise: 20_000_000 });
  assert.equal(reply.new.total_tax_paise, 10_725_000);
  assert.equal(reply.old.total_tax_paise, 26_715_000);
});

test('problems come back as { ok: false, error } instead of crashing', () => {
  const reply = engine.calculate({ salary_gross_paise: 1.5 });
  assert.equal(reply.ok, false);
  assert.match(reply.error, /whole number of paise/);
});