"""The one function the web app calls: JSON text in, JSON text out.

The browser (through Pyodide) can only pass simple values across to Python, so this module
turns text into a TaxpayerInputs, runs the engine, and turns the answer back into text.
It never raises: every problem comes back as {"ok": false, "error": "..."}.
"""

import json
from dataclasses import asdict, fields
from typing import Any

from taxengine.filing_rules import load_filing_data
from taxengine.flow import Flow, load_flow_data
from taxengine.guide import build_guide
from taxengine.pipeline import RegimeResult, TaxpayerInputs, compare_regimes
from taxengine.reconcile import CreditRow, parse_rows, reconcile
from taxengine.rules import RulesError, load_rules_data
from taxengine.summary import ReconciliationNote, build_summary

_INT_FIELDS = {f.name for f in fields(TaxpayerInputs) if f.name != "deductions_paise"}


def _whole_paise(value: Any, name: str) -> int:
    # bool is a kind of int in Python, so rule it out explicitly.
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{name} must be a whole number of paise, zero or more")
    return value


def _parse_inputs(request: str) -> TaxpayerInputs:
    try:
        raw = json.loads(request)
    except json.JSONDecodeError as error:
        raise ValueError(f"The request is not valid JSON: {error}") from error
    if not isinstance(raw, dict):
        raise ValueError("The request must be a JSON object")
    unknown = set(raw) - _INT_FIELDS - {"deductions_paise"}
    if unknown:
        raise ValueError(f"Unknown field(s): {', '.join(sorted(unknown))}")
    values: dict[str, Any] = {
        name: _whole_paise(raw[name], name) for name in _INT_FIELDS & set(raw)
    }
    deductions = raw.get("deductions_paise", {})
    if not isinstance(deductions, dict):
        raise ValueError('deductions_paise must be an object such as {"80C": 15000000}')
    values["deductions_paise"] = {
        str(section): _whole_paise(amount, f"deductions_paise.{section}")
        for section, amount in deductions.items()
    }
    return TaxpayerInputs(**values)


def _regime_to_dict(result: RegimeResult) -> dict[str, Any]:
    return asdict(result)  # nested TraceStep dataclasses become plain dicts too


def calculate_json(request: str, rules_json: str) -> str:
    try:
        rules = load_rules_data(json.loads(rules_json))
        comparison = compare_regimes(_parse_inputs(request), rules)
    except ValueError as error:  # RulesError and UnsupportedIncomeError are ValueErrors
        return json.dumps({"ok": False, "error": str(error)})
    return json.dumps(
        {
            "ok": True,
            "cheaper": comparison.cheaper,
            "saving_paise": comparison.saving_paise,
            "new": _regime_to_dict(comparison.new),
            "old": _regime_to_dict(comparison.old),
        }
    )


def reconcile_json(records_csv: str, statement_csv: str) -> str:
    """Compare two CSV files (text) and return the flags as JSON text. Never raises."""
    try:
        mine = _read_side("Your records file", records_csv)
        statement = _read_side("The statement file", statement_csv)
    except ValueError as error:
        return json.dumps({"ok": False, "error": str(error)})
    result = reconcile(mine, statement)
    return json.dumps(
        {
            "ok": True,
            "matched": result.matched,
            "mine_tax_total_paise": result.mine_tax_total_paise,
            "statement_tax_total_paise": result.statement_tax_total_paise,
            "flags": [{**asdict(flag), "kind": flag.kind.value} for flag in result.flags],
        }
    )


def _read_side(label: str, text: str) -> list[CreditRow]:
    try:
        return parse_rows(text)
    except ValueError as error:
        raise ValueError(f"{label}: {error}") from error


def _answers(answers_json: str) -> dict[str, bool]:
    try:
        raw = json.loads(answers_json)
    except json.JSONDecodeError as error:
        raise ValueError(f"The answers are not valid JSON: {error}") from error
    if not isinstance(raw, dict) or not all(isinstance(v, bool) for v in raw.values()):
        raise ValueError("The answers must be an object of yes/no values")
    return {str(key): value for key, value in raw.items()}


def _note(reconciliation_json: str) -> ReconciliationNote | None:
    if not reconciliation_json:
        return None
    raw = json.loads(reconciliation_json)
    return ReconciliationNote(
        matched=_whole_paise(raw["matched"], "matched"),
        flags=_whole_paise(raw["flags"], "flags"),
        statement_tax_total_paise=_whole_paise(
            raw["statement_tax_total_paise"], "statement_tax_total_paise"
        ),
    )


def summary_json(
    request: str,
    rules_json: str,
    filing_json: str,
    answers_json: str,
    reconciliation_json: str = "",
) -> str:
    """Build the return-ready summary and the filing guide. Never raises."""
    try:
        rules = load_rules_data(json.loads(rules_json))
        filing_raw = json.loads(filing_json)
        filing = load_filing_data(filing_raw["rules"])
        if rules.income_year not in filing:
            raise RulesError(f"no filing rules for income year {rules.income_year}")
        flows: dict[str, Flow] = {
            name: load_flow_data(raw) for name, raw in filing_raw["flows"].items()
        }
        summary = build_summary(
            _parse_inputs(request),
            rules,
            filing[rules.income_year],
            _answers(answers_json),
            _note(reconciliation_json),
        )
        guide = build_guide(summary, flows)
    except (ValueError, KeyError) as error:  # RulesError is a ValueError
        return json.dumps({"ok": False, "error": str(error)})
    return json.dumps(
        {
            "ok": True,
            "summary": {
                "income_year": summary.income_year,
                "form": summary.form,
                "regime": summary.regime,
                "blocks": [asdict(block) for block in summary.blocks],
                "warnings": list(summary.warnings),
                "checks": [asdict(check) for check in summary.form_choice.checks],
            },
            "guide": asdict(guide) if guide else None,
        }
    )
