# 0006: Firestore data model

Status: accepted
Date: 2026-12-10

## Context
The app stores what a salaried resident individual holds (see docs/data-inventory.md).
The rule of the whole design: one person must never be able to read or change another person's data.

## Decision
All data lives under users/{uid}, where uid is the signed-in person's Firebase Authentication id.

| Path | Holds |
|---|---|
| users/{uid} | profile: displayName, residency, ageBand |
| users/{uid}/years/{fy} | one financial year, for example 2025-26: assessmentYear, status |
| users/{uid}/years/{fy}/entries/{id} | one money fact: kind, amountPaise, label, optional section |
| users/{uid}/documents/{id} | one uploaded file's record: kind, fy, fileName, sizeBytes, sha256, storagePath, status |

Files themselves go to Cloud Storage at users/{uid}/documents/{docId}/{fileName}.

Rules that follow from this:
- Money is whole paise stored as an integer, never negative, never a string.
- A document starts as pending. The browser may move it to uploaded. Only trusted server code may set verified or rejected.
- The sha256 of a file never changes after it is recorded.
- Entry kinds are a fixed list that matches the engine's inputs.
- Anything not listed above is denied.

## Consequences
- The security rules are short enough to read in one sitting and to test completely.
- Querying across people (for example admin reports) is deliberately not possible from the browser.
- A new kind of data means a new path, a rule, and a test, in that order.