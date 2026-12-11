import test from 'node:test';
import assert from 'node:assert/strict';
import { parseRupees, formatInr, paiseToPlain } from '../../public/js/money.js';

test('whole rupees become paise', () => {
  assert.deepEqual(parseRupees('150000'), { ok: true, paise: 15_000_000 });
});

test('Indian commas, the rupee sign and spaces are ignored', () => {
  assert.deepEqual(parseRupees(' ₹ 15,00,000 '), { ok: true, paise: 150_000_000 });
});

test('one or two decimal places are read exactly, without floating point', () => {
  assert.deepEqual(parseRupees('0.1'), { ok: true, paise: 10 });
  assert.deepEqual(parseRupees('1234.56'), { ok: true, paise: 123_456 });
  assert.deepEqual(parseRupees('19.99'), { ok: true, paise: 1_999 });
});

test('an empty box means zero', () => {
  assert.deepEqual(parseRupees(''), { ok: true, paise: 0 });
  assert.deepEqual(parseRupees('   '), { ok: true, paise: 0 });
});

test('anything else is refused with a plain-words message', () => {
  for (const bad of ['abc', '-5', '1.234', '1,2,3x', '12.', '.5', '1e5', '99999999999']) {
    const result = parseRupees(bad);
    assert.equal(result.ok, false, bad);
    assert.match(result.error, /digits|too large/i, bad);
  }
});

test('formatInr groups digits the Indian way and always shows paise', () => {
  assert.equal(formatInr(0), '₹0.00');
  assert.equal(formatInr(99), '₹0.99');
  assert.equal(formatInr(123_456_789), '₹12,34,567.89');
  assert.equal(formatInr(100_000), '₹1,000.00');
  assert.equal(formatInr(-5_000), '-₹50.00');
});

test('paiseToPlain gives text a person can edit in a box', () => {
  assert.equal(paiseToPlain(15_000_000), '150000');
  assert.equal(paiseToPlain(123_456), '1234.56');
  assert.equal(paiseToPlain(5), '0.05');
  assert.equal(paiseToPlain(0), '');
});

test('what is shown in a box reads back to the same paise', () => {
  for (const paise of [0, 5, 99, 100, 123_456, 150_000_000]) {
    assert.deepEqual(parseRupees(paiseToPlain(paise)), { ok: true, paise });
  }
});