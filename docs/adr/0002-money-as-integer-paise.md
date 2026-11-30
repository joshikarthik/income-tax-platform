# ADR 0002: Money as Integer as ADRs

- Status: accepted
- Date: 2026-11-30

## Context
What goes wrong if you store money as a decimal number in Python?
- If money is stored as a decimal number in standard float, it will create binary round errors when simple math operations are applied on those numbers. For example, adding 0.1 and 0.2 in python will give a result, 0.300000000004 which is not equal to 0.3. 

## Decision
What did you decide?
- I haven't decided anything yet.

## Alternatives considered
What else could you have done, and why not?
- to verify

## Consequences
What gets easier, and what gets harder?
- to verify