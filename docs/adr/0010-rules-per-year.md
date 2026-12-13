# 0010: One rules file per year, chosen by income year

Status: accepted

## Decision
- Files in rules/ are named fyYYYY-YY.yaml (Income-tax Act, 1961) or tyYYYY-YY.yaml (Income-tax Act, 2025). The year in the name must equal income_year inside.
- The key everywhere is the income year (e.g. 2025-26), because the 1961 Act's assessment year (2026-27) does not exist in the 2025 Act.
- Scenarios may say income_year directly; old ones that only say assessment_year are mapped (2026-27 -> 2025-26).
- Every rule year needs at least one scenario.
- rules/section-map.yaml records the section number of each concept in both Acts, with the official page and the date it was read. Empty or placeholder values are refused.
- No figure goes into a rules file without a source link and date.

## Known wart
The Phase 5 Firestore rules require a field called assessmentYear on a year document. For a 2025-Act year we store the tax year in that field. A later migration can rename it; changing security rules is a bigger step than this phase.