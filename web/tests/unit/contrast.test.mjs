import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

// Reads the colours from tokens.css and checks that text is readable (WCAG AA = 4.5 : 1).
const css = readFileSync(new URL('../../public/css/tokens.css', import.meta.url), 'utf8');
const color = (name) => {
  const m = new RegExp(`--${name}:\\s*(#[0-9a-fA-F]{6})`).exec(css);
  assert.ok(m, `token --${name} not found`);
  return m[1];
};
const channel = (hex, i) => {
  const v = parseInt(hex.slice(1 + 2 * i, 3 + 2 * i), 16) / 255;
  return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
};
const luminance = (hex) => 0.2126 * channel(hex, 0) + 0.7152 * channel(hex, 1) + 0.0722 * channel(hex, 2);
const ratio = (a, b) => {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
};

const PAIRS = [
  ['text', 'bg'], ['text', 'surface'], ['muted', 'bg'], ['muted', 'surface'],
  ['on-primary', 'primary'], ['primary', 'surface'], ['danger', 'surface'], ['good-text', 'good-bg'],
];
for (const [fg, bg] of PAIRS) {
  test(`--${fg} on --${bg} is readable`, () => {
    const r = ratio(color(fg), color(bg));
    assert.ok(r >= 4.5, `${fg} on ${bg} is only ${r.toFixed(2)} : 1`);
  });
}