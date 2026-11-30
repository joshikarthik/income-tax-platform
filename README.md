# Income Tax Platform

[![CI](https://github.com/joshikarthik/income-tax-platform/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/joshikarthik/income-tax-platform/actions/workflows/ci.yml)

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

## Licence

MIT