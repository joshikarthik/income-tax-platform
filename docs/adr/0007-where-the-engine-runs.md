# 0007: Where the Python engine runs

Status: accepted
Date: 2026-12-10

## Context
The engine is pure Python with no web or Firebase code. The web app needs to call it.
During phases 5 and 6 the project stays on the free Firebase plan. Read on 2026-12-10: The Spark (no-cost) plan allows Hosting (10 GB storage, 360 MB/day transfer), Authentication, Firestore, and local emulators without a billing account, but it does not allow deploying Cloud Functions or using Google Cloud Run.

## Options considered

| Option | Free-plan friendly? | Notes you verified |
|---|---|---|
| A. Cloud Functions for Firebase (Python) | no | Supports Python (plus Node.js/TypeScript and experimental Dart); requires the pay-as-you-go Blaze plan to deploy; includes a free monthly quota of 2M invocations, 400,000 GB-seconds, 200,000 GHz-seconds, and 5 GB outbound data. |
| B. A container on Cloud Run | no | Requires a Google Cloud Billing account (Blaze plan); includes a monthly free tier of 2M requests, 360,000 GiB-seconds of memory, 180,000 vCPU-seconds of compute, and 1 GB outbound data (in eligible US regions). |
| C. Run the engine locally only (a small local web service) | yes | works for development and a recorded demo, not for a public live demo |

## Decision
Until the project moves to Blaze: option C for development. When a public demo is needed: Option A (Cloud Functions for Firebase in Python), because it integrates natively with the Firebase CLI, project authentication, and Hosting rewrites without requiring Docker container management, while comfortably covering demo traffic under its monthly free tier.
Before upgrading, set a budget alert and read the current quota pages again.

## Consequences
- The engine stays free of any hosting code, so the choice can change later without touching it.
- The web app calls one function, "compare regimes for this input", so the hosting choice is hidden behind it.

## Update (phase 6)
Decision: the engine runs in the browser with Pyodide. The calculator needs no server, no
cost and no network call for tax figures, so the live demo works on the free Spark plan.
A Cloud Function stays an option once the project moves to Blaze (for example to compute on
trusted ground before a return is filed). The engine package is the same either way.