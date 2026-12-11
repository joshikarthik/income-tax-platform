// The form: which boxes exist, and how what is typed becomes a request for the engine.
// This file never touches the page, so it can be tested without a browser.

import { paiseToPlain, parseRupees } from './money.js';

// `to` says where the amount goes in the engine request; `section` marks a deduction.
export const FIELDS = [
  { id: 'salary', group: 'Income', kind: 'salary', label: 'Gross salary for the year', to: 'salary_gross_paise',
    help: 'Total salary before any deductions. Form 16 Part B shows it.' },
  { id: 'basic', group: 'Income', kind: 'basic_salary', label: 'Basic salary for the year', to: 'basic_salary_paise',
    help: 'Only the "basic" part of the salary slip. Needed to cap employer NPS.' },
  { id: 'other', group: 'Income', kind: 'other_income', label: 'Other income', to: 'other_income_paise',
    help: 'Interest, rent and similar income that is not salary or share gains.' },
  { id: 'stcg', group: 'Share gains', kind: 'stcg_equity', label: 'Short-term gains on listed shares', to: 'stcg_equity_paise',
    help: 'Profit on shares or equity funds sold within 12 months.' },
  { id: 'ltcg', group: 'Share gains', kind: 'ltcg_equity', label: 'Long-term gains on listed shares', to: 'ltcg_equity_paise',
    help: 'Profit on shares or equity funds sold after 12 months. Enter the full gain.' },
  { id: 'tds', group: 'Tax already paid', kind: 'tds', label: 'TDS already deducted', to: 'tds_paise',
    help: 'Tax your employer or bank already paid for you. Form 26AS shows it.' },
  { id: 'advance', group: 'Tax already paid', kind: 'advance_tax', label: 'Advance tax paid', to: 'advance_tax_paise',
    help: 'Tax you paid yourself during the year.' },
  { id: 'd80c', group: 'Deductions', kind: 'deduction', label: 'Section 80C investments', section: '80C',
    help: 'PPF, ELSS, life insurance and similar. Old regime only.' },
  { id: 'd80d', group: 'Deductions', kind: 'deduction', label: 'Section 80D health insurance', section: '80D',
    help: 'Health insurance premium paid. Old regime only.' },
  { id: 'd80tta', group: 'Deductions', kind: 'deduction', label: 'Section 80TTA savings interest', section: '80TTA',
    help: 'Interest on savings accounts. Old regime only.' },
  { id: 'd80ccd2', group: 'Deductions', kind: 'deduction', label: 'Employer NPS contribution (80CCD2)', section: '80CCD2',
    help: 'Your employer\'s contribution to your NPS account. Both regimes allow part of it.' },
];

/**
 * @param {Object<string,string>} raw  what was typed, keyed by field id
 * @returns {{request: object, errors: Object<string,string>}}
 */
export function readForm(raw) {
  const request = {};
  const errors = {};
  const deductions = {};
  const paise = {};

  for (const field of FIELDS) {
    const parsed = parseRupees(raw[field.id] ?? '');
    if (!parsed.ok) {
      errors[field.id] = parsed.error;
      continue;
    }
    paise[field.id] = parsed.paise;
    if (parsed.paise === 0) continue; // leave zero boxes out of the request
    if (field.section) deductions[field.section] = parsed.paise;
    else request[field.to] = parsed.paise;
  }

  if (!errors.basic && !errors.salary && (paise.basic ?? 0) > (paise.salary ?? 0)) {
    errors.basic = 'Basic salary cannot be more than gross salary.';
  }
  if (!errors.d80ccd2 && (paise.d80ccd2 ?? 0) > 0 && (paise.basic ?? 0) === 0) {
    errors.d80ccd2 = 'Enter your basic salary above first; employer NPS is capped as a share of it.';
  }
  if (Object.keys(deductions).length > 0) request.deductions_paise = deductions;
  return { request, errors };
}

/** The request as database entries (one per non-zero amount), shaped as the Firestore rules expect. */
export function toEntries(request) {
  const entries = [];
  for (const field of FIELDS) {
    const amountPaise = field.section
      ? request.deductions_paise?.[field.section]
      : request[field.to];
    if (!amountPaise) continue;
    const entry = { id: field.id, kind: field.kind, amountPaise, label: field.label };
    if (field.section) entry.section = field.section;
    entries.push(entry);
  }
  return entries;
}

/** Database entries back into text for the form boxes, keyed by field id. */
export function fromEntries(entries) {
  const boxes = {};
  for (const entry of entries) {
    const field = FIELDS.find((f) =>
      f.kind === entry.kind && (f.section ?? null) === (entry.section ?? null));
    if (field) boxes[field.id] = paiseToPlain(entry.amountPaise);
  }
  return boxes;
}