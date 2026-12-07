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
- persona: age_band, residency
- inputs: salary_gross_paise, other income, deductions
- expected_new_regime and expected_old_regime: taxable_income_paise, tax_before_cess_paise, cess_paise, total_tax_paise
- oracle: tool name, date, assessment year selected
- notes