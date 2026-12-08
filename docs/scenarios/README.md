# Scenarios

Each file is one invented person and the official expected result.

## File naming
`S<two digits>-<short-description>.yaml`, for example `S01-salaried-15-lakh.yaml`.

## Rules
- All money is in whole paise (Rs 1 = 100 paise).
- Every expected figure comes from the official calculator, not from my own arithmetic.
- The person is invented. No real names or PAN numbers.
- Each file records the source, the date and the assessment year.

## Fields
- id, title, assessment_year, status (draft or verified)
- requires_phase (optional): the engine phase a scenario needs; leave it out for phase 3
- rounding (optional): nearest_10_rupees if the calculator rounds its totals; leave it out otherwise
- persona: age_band, residency
- inputs: salary_gross_paise, other_income_paise, and one deductions_<section>_paise line per deduction, for example deductions_80c_paise
- expected_new_regime and expected_old_regime, each with: taxable_income_paise, slab_tax_paise, rebate_paise, tax_after_rebate_paise, cess_paise, total_tax_paise
- oracle: tool name, date, assessment year selected
- notes