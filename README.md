# Income Tax Platform

[![CI](https://github.com/joshikarthik/income-tax-platform/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/joshikarthik/income-tax-platform/actions/workflows/ci.yml)

## Status

Engine version 0.1 is working: salary and other income, deductions 80C, 80D and 80TTA, both tax regimes, rebate with marginal relief, cess, capital gains on listed equity, employer NPS, TDS and advance tax, property tests, and the limits (no basic exemption adjustment, no surcharge above Rs 50 lakh, equity only). Listing limits is what makes a portfolio project credible. and a step-by-step explanation of every figure. Scenarios verified against the official calculator are the tests.

## Try the engine

From the `engine` folder:

    uv sync
    uv run pytest
    uv run python -m taxengine ../docs/scenarios/S01-salaried-15-lakh.yaml

The last command prints the explanation for a scenario and says which regime is cheaper.

## How it is built

- Rules are data, in `rules/`, with a source link and date for every figure.
- Money is whole paise; no floating point.
- Every scenario in `docs/scenarios` is checked against the engine in CI.
- Decisions are recorded in `docs/adr`.

A personal tax workbench for India: it computes income tax under the old and
new regimes, explains every figure, and prepares a return-ready summary and a
guided walkthrough for filing on the official portal.

**Status:** in progress (phase 1: foundations).

## What this is not

- It does not file returns for you. You do the filing and e-verification on the
  official portal.
- It is not tax advice. Check results against official sources.
- It uses synthetic data only. No real personal or financial data belongs here.

## Project layout

- `engine/`: the tax engine (Python)
- `rules/`: tax rules as versioned data
- `docs/`: decision records, verified scenarios, filing notes

## Development

    cd engine
    uv sync --locked
    uv run pytest

## The web app

Live demo:  https://taxcompass-demo.web.app (synthetic data only).

![Calculator on a phone](docs/screenshots/app-phone.png)

The page runs the real Python tax engine in your browser with Pyodide, shows the old and new
regimes side by side, and explains every step. Accounts, saved figures and the document vault
use Firebase, protected by the security rules in `firebase/`. See ADR 0008 for why there is no
framework.

Run it locally: `cd web`, `npm install`, `npm run build`, `npm run serve`.

## Licence

MIT