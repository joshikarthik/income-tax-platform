# 0005: The engine keeps exact paise; rounding happens only at the edges

Status: accepted
Date: 2026-12-08

## Context
The department's calculator shows cess and total tax with the paise dropped
(scenarios S04b and S04d). Sections 288A and 288B say: <what you read, in your words, with the date>.
We have not verified that the calculator's display equals what a filed return must show.

## Decision
The engine computes in exact paise and never rounds. A scenario may say `rounding: drop_paise`;
then the test runner floors cess, total tax, payable and refund to whole rupees before comparing.

## Consequences
- Engine results are exact and easy to property-test.
- Display and return-ready rounding is a later, separate decision (phase 8), made once from official text.
- If the official rule turns out to differ from the calculator, only the display layer changes.