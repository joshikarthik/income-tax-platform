# 0012 Form choice is data

Status: accepted

## Context
Which of ITR-1 and ITR-2 a person may use depends on limits and questions that change.

## Decision
The limits and questions live in rules/filing-rules.yaml with a source and a date. The code
only compares facts against that file, says in words why a form is ruled out, and prefers
ITR-1 when both fit. An unanswered question rules a form out. The tool covers only ITR-1
and ITR-2 and says so when neither fits.

## Consequences
A change in the department's rules is a data change with its own test, not a code change.