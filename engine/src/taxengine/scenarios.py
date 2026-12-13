"""Load a scenario file, run the engine on it and report any differences."""

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from taxengine.pipeline import RegimeResult, TaxpayerInputs, compute_regime
from taxengine.rulebook import income_year_of_assessment_year
from taxengine.rules import RuleSet

EXPECTED_FIELDS = (
    "taxable_income_paise",
    "slab_tax_paise",
    "rebate_paise",
    "tax_after_rebate_paise",
    "cess_paise",
    "total_tax_paise",
)
# Fields a scenario may also state. A scenario that lists one of these is checked on it too.
OPTIONAL_FIELDS = (
    "special_rate_tax_paise",
    "taxes_paid_paise",
    "payable_paise",
    "refund_paise",
)
ROUNDED_FIELDS = ("cess_paise", "total_tax_paise", "payable_paise", "refund_paise")
SIMPLE_INPUTS = {
    "salary_gross_paise": "salary_gross_paise",
    "other_income_paise": "other_income_paise",
    "basic_salary_paise": "basic_salary_paise",
    "stcg_equity_paise": "stcg_equity_paise",
    "ltcg_equity_paise": "ltcg_equity_paise",
    "tds_paise": "tds_paise",
    "advance_tax_paise": "advance_tax_paise",
}
TOP_LEVEL_KEYS = {
    "id",
    "income_year",
    "title",
    "assessment_year",
    "status",
    "persona",
    "inputs",
    "expected_new_regime",
    "expected_old_regime",
    "oracle",
    "notes",
    "requires_phase",
    "rounding",
}
DEDUCTION_KEY = re.compile(r"^deductions_(\w+)_paise$")


class ScenarioError(ValueError):
    """The scenario file is malformed."""


@dataclass(frozen=True, slots=True)
class Scenario:
    id: str
    income_year: str
    requires_phase: int
    rounding: str  # "none" or "drop_paise"
    inputs: TaxpayerInputs
    expected: dict[str, dict[str, int]]  # regime name -> field -> paise


def _whole_paise(value: Any, where: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ScenarioError(f"{where}: expected whole paise (a non-negative integer)")
    return value


def _income_year(raw: dict[str, Any], file_name: str) -> str:
    """The year a scenario belongs to: stated directly, or worked out from its assessment year."""
    if "income_year" in raw:
        return str(raw["income_year"])
    if "assessment_year" in raw:
        try:
            return income_year_of_assessment_year(str(raw["assessment_year"]))
        except ValueError as error:
            raise ScenarioError(f"{file_name}: {error}") from error
    raise ScenarioError(f"{file_name}: needs an income_year (or an assessment_year)")


def _parse_inputs(raw: Any) -> TaxpayerInputs:
    if not isinstance(raw, dict):
        raise ScenarioError("inputs: expected a mapping")
    simple: dict[str, int] = {}
    deductions: dict[str, int] = {}
    for key, value in raw.items():
        where = f"inputs.{key}"
        match = DEDUCTION_KEY.match(str(key))
        if key in SIMPLE_INPUTS:
            simple[SIMPLE_INPUTS[key]] = _whole_paise(value, where)
        elif match:
            deductions[match.group(1).upper()] = _whole_paise(value, where)
        else:
            raise ScenarioError(f"{where}: this engine version does not understand this input")
    return TaxpayerInputs(deductions_paise=deductions, **simple)


def scenario_phase(path: Path) -> int:
    """The engine phase a scenario needs. Scenarios without the field need phase 3."""
    with path.open(encoding="utf-8") as handle:
        raw = yaml.safe_load(handle)
    if isinstance(raw, dict):
        return int(raw.get("requires_phase", 3))
    return 3


def load_scenario(path: Path) -> Scenario:
    with path.open(encoding="utf-8") as handle:
        raw = yaml.safe_load(handle)
    if not isinstance(raw, dict):
        raise ScenarioError(f"{path.name}: expected a mapping at the top level")
    extra = set(raw) - TOP_LEVEL_KEYS
    if extra:
        raise ScenarioError(f"{path.name}: unexpected keys {sorted(extra)}")
    requires_phase = raw.get("requires_phase", 3)
    rounding = raw.get("rounding", "none")
    if rounding not in ("none", "drop_paise"):
        raise ScenarioError(f"{path.name}: rounding must be 'none' or 'drop_paise'")
    income_year = _income_year(raw, path.name)
    inputs = _parse_inputs(raw.get("inputs"))
    expected: dict[str, dict[str, int]] = {}
    for regime, key in (("new", "expected_new_regime"), ("old", "expected_old_regime")):
        block = raw.get(key)
        required = set(EXPECTED_FIELDS)
        if not isinstance(block, dict) or not required <= set(block):
            raise ScenarioError(f"{path.name}: {key} must have at least {list(EXPECTED_FIELDS)}")
        unknown = set(block) - required - set(OPTIONAL_FIELDS)
        if unknown:
            raise ScenarioError(f"{path.name}: {key} has unknown fields {sorted(unknown)}")
        expected[regime] = {f: _whole_paise(v, f"{key}.{f}") for f, v in block.items()}
    return Scenario(str(raw["id"]), income_year, int(requires_phase), rounding, inputs, expected)


def _actual(result: RegimeResult, rounding: str) -> dict[str, int]:
    values = {field: getattr(result, field) for field in (*EXPECTED_FIELDS, *OPTIONAL_FIELDS)}
    if rounding == "drop_paise":
        # The official calculator shows these with the paise dropped.
        for field in ROUNDED_FIELDS:
            values[field] = values[field] // 100 * 100
    return values


def run_scenario(scenario: Scenario, rules: RuleSet) -> list[str]:
    """Return a list of differences. An empty list means the scenario passes."""
    problems: list[str] = []
    for regime in ("new", "old"):
        result = compute_regime(scenario.inputs, rules, regime)
        actual = _actual(result, scenario.rounding)
        for field, want in scenario.expected[regime].items():
            if actual[field] != want:
                got = actual[field]
                problems.append(f"{scenario.id} {regime} {field}: expected {want}, got {got}")
    return problems
