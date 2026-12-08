# 0004: Engine layout and rules

Date: 2026-12-08
Status: accepted

## Context
The engine computes tax. Tax rules change every year, and wrong money handling would silently produce wrong tax.

## Decision
- The engine is a plain Python package in engine/src/taxengine. It imports nothing from Firebase or any web code, so it can be tested alone.
- Modules: money (paise helpers), rules (loads and validates the rules file), trace (explanation steps), pipeline (the calculation), scenarios (checks the engine against scenario files).
- Every tax figure lives in a rules file under rules/, as data with a source link and date. No tax figure appears in Python code.
- Money is a whole number of paise in an int. Percentages are whole numbers. No floating point for money.
- The loader rejects an incomplete or malformed rules file.
- The engine refuses input it does not support (surcharge range, unknown deduction sections) instead of guessing.
- The engine never rounds: it computes exact paise. The official calculator shows cess and total tax with the paise dropped, so a scenario file may declare rounding: drop_paise, and the test then drops the paise from the engine's cess and total before comparing.

## Consequences
- A new tax year is a new rules file, not a code change, unless the law's structure changes.
- Every figure the engine produces carries a trace step naming the rule it came from.