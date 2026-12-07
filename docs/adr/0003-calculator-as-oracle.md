# 0003: The official calculator is the oracle for expected results

Date: 2026-12-07
Status: accepted

## Context
The engine must compute tax correctly. Expected results written from my own arithmetic or from articles could share my mistakes. Official pages sometimes disagree with each other.

## Decision
Every expected result in a scenario comes from the Income Tax Department's calculator, with the date and assessment year recorded. Rule figures come from official pages with a link, a date and a status. Disagreements are recorded as conflicts and resolved against the calculator and the Act.

## Consequences
- Scenarios are slower to write but trustworthy.
- If the calculator changes, scenarios must be re-verified and the date updated.
- A scenario the calculator does not cover is marked draft.