import test from 'node:test';
import assert from 'node:assert/strict';
import { FIELDS, fromEntries, readForm, toEntries } from '../../public/js/form.js';

test('empty form gives an empty request and no errors', () => {
  const { request, errors } = readForm({});
  assert.deepEqual(request, {});
  assert.deepEqual(errors, {});
});

test('values map to the engine request in paise', () => {
  const { request, errors } = readForm({
    salary: '15,00,000',
    basic: '6,00,000',
    other: '12,000',
    stcg: '1000',
    ltcg: '2,00,000',
    tds: '50,000',
    advance: '0',
    d80c: '1,50,000',
    d80d: '25000',
    d80tta: '',
    d80ccd2: '60000',
  });
  assert.deepEqual(errors, {});
  assert.deepEqual(request, {
    salary_gross_paise: 150_000_000,
    basic_salary_paise: 60_000_000,
    other_income_paise: 1_200_000,
    stcg_equity_paise: 100_000,
    ltcg_equity_paise: 20_000_000,
    tds_paise: 5_000_000,
    deductions_paise: { '80C': 15_000_000, '80D': 2_500_000, '80CCD2': 6_000_000 },
  });
});

test('each bad box gets its own message, keyed by field id', () => {
  const { errors } = readForm({ salary: 'ten lakh', tds: '-5' });
  assert.deepEqual(Object.keys(errors).sort(), ['salary', 'tds']);
  assert.match(errors.salary, /digits/i);
});

test('basic salary cannot be more than gross salary', () => {
  const { errors } = readForm({ salary: '5,00,000', basic: '6,00,000' });
  assert.match(errors.basic, /more than/i);
});

test('employer NPS needs a basic salary', () => {
  const { errors } = readForm({ d80ccd2: '10000' });
  assert.match(errors.d80ccd2, /basic salary/i);
});

test('every field has an id, a label and help text', () => {
  for (const f of FIELDS) {
    assert.ok(f.id && f.label && f.help, f.id);
  }
});

test('a request becomes database entries that match the Firestore rules', () => {
  const { request } = readForm({ salary: '10,00,000', d80c: '1,50,000', tds: '5000' });
  const entries = toEntries(request);
  assert.deepEqual(entries, [
    { id: 'salary', kind: 'salary', amountPaise: 100_000_000, label: 'Gross salary for the year' },
    { id: 'tds', kind: 'tds', amountPaise: 500_000, label: 'TDS already deducted' },
    { id: 'd80c', kind: 'deduction', amountPaise: 15_000_000, label: 'Section 80C investments', section: '80C' },
  ]);
  for (const e of entries) assert.ok(e.label.length <= 100);
});

test('entries read back into the same form boxes', () => {
  const { request } = readForm({ salary: '10,00,000', d80c: '1,50,000', ltcg: '2500.50' });
  const boxes = fromEntries(toEntries(request));
  assert.deepEqual(boxes, { salary: '1000000', d80c: '150000', ltcg: '2500.5' });
});