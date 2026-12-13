# 0009: Reconciliation matching rules

Status: accepted

## Decision
- Two sides: my records, and the department's statement of tax deducted (Form 26AS / AIS, TDS part).
- A row is matched by the pair (deductor TAN, section). Several rows with the same pair are added up first (quarterly returns).
- Tolerance: the amount paid may differ by Rs 1 (100 paise); tax deducted must match to the paisa.
- Three flags: missing_in_records, missing_in_statement, amount_differs.
- Every flag carries a plain-words action. Nothing is fixed automatically.
- The files are read in the browser only. They are never uploaded or stored.
- The file layout here is a simplified stand-in for the real statement. Mapping the real statement is a later, separate step.

## Why
Tax shown in the statement is what the department will credit to me. Any difference is money at risk, so the tolerance on tax is zero.