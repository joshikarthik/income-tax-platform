"""Generate fake taxpayers for demos and tests. Never uses real data.

Every taxpayer is built from a seed, so the same seed always gives the same people.
Each one is checked against the engine, so the demo data can never contain a case
the engine refuses.

Usage (from the engine folder):
    uv run python -m taxengine.synthetic --count 10 --seed 1 --out ../data/synthetic/taxpayers.json
"""

import argparse
import hashlib
import json
import random
import sys
from pathlib import Path
from typing import Any

from taxengine.pipeline import TaxpayerInputs, UnsupportedIncomeError, compare_regimes
from taxengine.rules import RuleSet, load_rules

RUPEE = 100
FINANCIAL_YEAR = "2025-26"
ASSESSMENT_YEAR = "2026-27"


def _rupees(rng: random.Random, low: int, high: int, step: int = 1_000) -> int:
    """A random whole-rupee amount between low and high, in steps, returned as paise."""
    return rng.randrange(low // step, high // step + 1) * step * RUPEE


def _inputs(rng: random.Random) -> TaxpayerInputs:
    salary = _rupees(rng, 800_000, 3_800_000)
    deductions: dict[str, int] = {}
    if rng.randrange(2):
        deductions["80C"] = _rupees(rng, 20_000, 150_000)
    if rng.randrange(2):
        deductions["80D"] = _rupees(rng, 5_000, 25_000)
    other = 0
    if rng.randrange(2):
        other = _rupees(rng, 5_000, 100_000)
        deductions["80TTA"] = min(other, 10_000 * RUPEE)
    basic = salary * 4 // 10 // RUPEE * RUPEE
    if rng.randrange(3) == 0:
        deductions["80CCD2"] = basic * 10 // 100 // RUPEE * RUPEE
    stcg = _rupees(rng, 10_000, 400_000) if rng.randrange(3) == 0 else 0
    ltcg = _rupees(rng, 50_000, 400_000) if rng.randrange(3) == 0 else 0
    return TaxpayerInputs(
        salary_gross_paise=salary,
        other_income_paise=other,
        deductions_paise=deductions,
        basic_salary_paise=basic,
        stcg_equity_paise=stcg,
        ltcg_equity_paise=ltcg,
    )


def _entries(inputs: TaxpayerInputs) -> list[dict[str, Any]]:
    rows: list[tuple[str, int, str, str | None]] = [
        ("salary", inputs.salary_gross_paise, "Gross salary", None),
        ("basic_salary", inputs.basic_salary_paise, "Basic salary", None),
        ("other_income", inputs.other_income_paise, "Bank interest", None),
        ("stcg_equity", inputs.stcg_equity_paise, "Short-term gain, listed equity", None),
        ("ltcg_equity", inputs.ltcg_equity_paise, "Long-term gain, listed equity", None),
        ("tds", inputs.tds_paise, "Tax deducted at source", None),
        ("advance_tax", inputs.advance_tax_paise, "Advance tax paid", None),
    ]
    for deduction_section, deduction_amount in sorted(inputs.deductions_paise.items()):
        rows.append(
            ("deduction", deduction_amount, f"Section {deduction_section}", deduction_section)
        )
    entries: list[dict[str, Any]] = []
    for kind, amount, label, section in rows:
        if amount > 0:
            entry: dict[str, Any] = {"kind": kind, "amountPaise": amount, "label": label}
            if section is not None:
                entry["section"] = section
            entries.append(entry)
    return entries


def _documents(taxpayer_id: str, inputs: TaxpayerInputs) -> list[dict[str, Any]]:
    wanted = ["salary_slip", "form16"]
    if inputs.other_income_paise:
        wanted.append("interest_certificate")
    if "80C" in inputs.deductions_paise:
        wanted.append("investment_proof")
    if "80D" in inputs.deductions_paise:
        wanted.append("health_premium_receipt")
    if inputs.stcg_equity_paise or inputs.ltcg_equity_paise:
        wanted.append("capital_gains_statement")
    documents: list[dict[str, Any]] = []
    for kind in wanted:
        content = f"synthetic {kind} for {taxpayer_id}".encode()
        documents.append(
            {
                "id": f"{taxpayer_id}-{kind}",
                "kind": kind,
                "fy": FINANCIAL_YEAR,
                "fileName": f"synthetic-{kind}.pdf",
                "sizeBytes": len(content),
                "sha256": hashlib.sha256(content).hexdigest(),
                "status": "pending",
            }
        )
    return documents


def generate(count: int, seed: int, rules: RuleSet) -> list[dict[str, Any]]:
    """Return `count` fake taxpayers, each one computable by the engine."""
    rng = random.Random(seed)
    taxpayers: list[dict[str, Any]] = []
    while len(taxpayers) < count:
        number = len(taxpayers) + 1
        taxpayer_id = f"demo-{number:03d}"
        inputs = _inputs(rng)
        try:
            new_total = compare_regimes(inputs, rules).new.total_tax_paise
        except UnsupportedIncomeError:
            continue
        # TDS is a rounded share of the new-regime tax, so some people owe and some get refunds.
        share = rng.randrange(70, 111)
        tds = new_total * share // 100 // (100 * RUPEE) * (100 * RUPEE)
        inputs = TaxpayerInputs(
            salary_gross_paise=inputs.salary_gross_paise,
            other_income_paise=inputs.other_income_paise,
            deductions_paise=inputs.deductions_paise,
            basic_salary_paise=inputs.basic_salary_paise,
            stcg_equity_paise=inputs.stcg_equity_paise,
            ltcg_equity_paise=inputs.ltcg_equity_paise,
            tds_paise=tds,
        )
        taxpayers.append(
            {
                "id": taxpayer_id,
                "profile": {
                    "displayName": f"Demo Taxpayer {number:03d}",
                    "residency": "resident",
                    "ageBand": "below_60",
                },
                "year": {
                    "fy": FINANCIAL_YEAR,
                    "assessmentYear": ASSESSMENT_YEAR,
                    "status": "draft",
                },
                "entries": _entries(inputs),
                "documents": _documents(taxpayer_id, inputs),
            }
        )
    return taxpayers


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Generate synthetic taxpayers.")
    parser.add_argument("--count", type=int, default=10)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv[1:])
    rules = load_rules(Path(__file__).resolve().parents[3] / "rules" / "fy2025-26.yaml")
    people = generate(args.count, args.seed, rules)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(people, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {len(people)} synthetic taxpayers to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
