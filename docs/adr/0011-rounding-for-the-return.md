# 0011 Rounding for the return

Status: accepted

## Context
The engine works in exact paise and never rounds (ADR 0005). The return form asks for
figures rounded in a particular way. The rule is in the department's own text, linked
in rules/filing-rules.yaml with the date it was read.

## Decision
The engine stays exact. Only the summary rounds, using the steps in filing-rules.yaml,
half up (money.round_to_nearest). Rounded tax is compared with taxes paid to give the
rounded payable or refund. The exact figures are always shown next to the rounded ones.

## Consequences
If the department's rule says something different from half up, change round_to_nearest
and its tests, not the engine. Source: PASTE the link and the date you read it.