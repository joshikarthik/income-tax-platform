# India income-tax personal accountant (learning project)

**Status:** in progress. Calculation, reconciliation, summary and guided filing work on
synthetic data. It is a learning tool, not tax advice, and it files nothing.

## The problem

A salaried person in India has to pick between two tax regimes, make sure the tax already
deducted matches what the department has on record, and then work out the right figures
for the right return form. The rules change every year and the reasoning is easy to lose.
I built this to do that for my own finances and to learn how a tax calculation can be made
exact, explainable and testable, instead of trusting a number from a website.

## What it does

- Calculates tax under both regimes for Financial Year 2025-26 (Income-tax Act 1961) and
  has rules for Tax Year 2026-27 (Income-tax Act 2025), with an explanation trace for every
  figure.
- Compares your own records of tax deducted with the department's statement and flags each
  difference in plain words.
- Chooses between ITR-1 and ITR-2 from sourced limits and says why a form is ruled out.
- Produces a nine-block return-ready summary (exact and rounded figures) and a step-by-step
  guide to the official portal, built from the department's manuals. You file; the app
  never does.

## How it is built

```mermaid
flowchart LR
  R[rules/*.yaml<br>tax rules per year] --> E[Python engine<br>exact paise, no rounding]
  F[rules/filing-rules.yaml<br>docs/filing-flow/*.yaml] --> S[summary and guide]
  E --> S
  E --> P[Pyodide: the same engine in the browser]
  S --> P
  P --> W[Plain JavaScript web app]
  W --> D[(Firebase: sign-in, saved figures, document vault)]
```

Tax rules are data files, one per year, each figure with a source link and the date it was
read. The engine works in whole paise and never rounds; rounding for the return happens
only in the summary. The browser runs the same Python engine through Pyodide, so there is
one implementation of the tax logic, tested once.

## Decisions

- [ADR 0001](docs/adr/0001-record-decisions.md): decisions are written down as short records.
- [ADR 0002](docs/adr/0002-money-as-integer-paise.md): money is stored as whole paise, never floats.
- [ADR 0003](docs/adr/0003-calculator-as-oracle.md): the department's calculator is the reference for test scenarios.
- [ADR 0004](docs/adr/0004-engine-layout.md): how the engine code is organised.
- [ADR 0005](docs/adr/0005-engine-keeps-exact-paise.md): the engine never rounds; rounding is a separate, later decision.
- [ADR 0006](docs/adr/0006-firestore-data-model.md): how saved data is laid out in Firestore.
- [ADR 0007](docs/adr/0007-where-the-engine-runs.md): where the engine runs.
- [ADR 0008](docs/adr/0008-plain-javascript-frontend.md): plain JavaScript, no framework.
- [ADR 0009](docs/adr/0009-reconciliation-rules.md): how records and the statement are matched.
- [ADR 0010](docs/adr/0010-rules-per-year.md): one rules file per income year.
- [ADR 0011](docs/adr/0011-rounding-for-the-return.md): rounding happens only in the summary.
- [ADR 0012](docs/adr/0012-form-choice-is-data.md): form choice is data with sources.

## How it is tested

- Engine: pytest, including property-based tests (Hypothesis) and boundary tests just under
  and just over each form limit. One test is marked as an expected failure until forms for Tax Year 2026-27 are published.
- Test scenarios were checked against the department's own calculator.
- Web: unit tests, tests that run the real Python engine in Pyodide under Node, and a
  click-through test in a real Chromium browser that includes a phone-width check.
- CI runs ruff (check and format), mypy, pytest, the web tests and the end-to-end test.

## Limits (what it does not do)

- Only ITR-1 and ITR-2, and only salary, other income and listed-equity gains.
- Surcharge, and incomes above Rs 50 lakh, are not supported yet.
- The guided filing walkthrough covers Assessment Year 2026-27 (Financial Year 2025-26).
  Tax Year 2026-27 has no published ITR form yet, so it has no filing guide.
- Synthetic data only. Never put real documents or figures in this project.
- The guide follows the department's manuals as read on 2026-12-14; the portal may have
  changed since. Some figures are marked as single-source or to-verify in the rules files.

## What I would do next

- Add more income types (house property, other capital gains) and the forms they need.
- Publish Tax Year 2026-27 filing rules and a guide once the department releases the forms.
- Review the layout on small phones and with a screen reader.

## Quick start

You need: Python with [uv](https://docs.astral.sh/uv/), Node.js with npm, and Java (only for
the Firebase emulators). The repository has these folders: `engine` (Python tax engine),
`rules` (tax and filing rules as data), `data` (synthetic test data), `docs` (decisions and
filing flows), `web` (the web app) and `firebase` (data layer, security rules and tests).

Run each block from the repository root. The commands are PowerShell-friendly.

Check the engine:

```powershell
cd engine
uv run ruff check .
uv run ruff format --check .
uv run mypy .
uv run pytest -q
cd ..
```

Build and test the web app (the build packages the engine and the rules for the browser, so
run it again after any change in `engine`, `rules` or `docs/filing-flow`):

```powershell
cd web
npm install
npm run build
npm test
npm run test:e2e
```

Run the web app locally and open the address it prints:

```powershell
npm run serve
```

Optional, to try sign-in and saving against the local Firebase emulators (synthetic data
only; the emulator project id starts with `demo-`). Start the emulators in one window, then
seed in another:

```powershell
cd firebase
npm install
npm run emulators
npm run seed
```

One engine test is marked as an expected failure until the department publishes forms for Tax Year 2026-27 (see Limits).

## Safety rules for this repository

- Synthetic data only. Never put real documents or figures in any Firebase project.
- Never commit `node_modules`, debug logs or secrets.
- Do not run `npm audit fix --force`.
- The live Firebase project stays on the free Spark plan.