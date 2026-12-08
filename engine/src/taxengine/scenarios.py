"""Load a scenario file, run the engine on it and report any differences."""

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from taxengine.pipeline import RegimeResult, TaxpayerInputs, compute_regime
from taxengine.rules import RuleSet

EXPECTED_FIELDS = (
    "taxable_income_paise",
    "slab_tax_paise",
    "rebate_paise",
    "tax_after_rebate_paise",
    "cess_paise",
    "total_tax_paise",
)
TOP_LEVEL_KEYS = {
    "id",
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
    requires_phase: int
    rounding: str  # "none" or "drop_paise"
    inputs: TaxpayerInputs
    expected: dict[str, dict[str, int]]  # regime name -> field -> paise


def _whole_paise(value: Any, where: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ScenarioError(f"{where}: expected whole paise (a non-negative integer)")
    return value


def _parse_inputs(raw: Any) -> TaxpayerInputs:
    if not isinstance(raw, dict):
        raise ScenarioError("inputs: expected a mapping")
    salary = 0
    other = 0
    deductions: dict[str, int] = {}
    for key, value in raw.items():
        where = f"inputs.{key}"
        match = DEDUCTION_KEY.match(str(key))
        if key == "salary_gross_paise":
            salary = _whole_paise(value, where)
        elif key == "other_income_paise":
            other = _whole_paise(value, where)
        elif match:
            deductions[match.group(1).upper()] = _whole_paise(value, where)
        else:
            raise ScenarioError(f"{where}: this engine version does not understand this input")
    return TaxpayerInputs(salary, other, deductions)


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
    inputs = _parse_inputs(raw.get("inputs"))
    expected: dict[str, dict[str, int]] = {}
    for regime, key in (("new", "expected_new_regime"), ("old", "expected_old_regime")):
        block = raw.get(key)
        if not isinstance(block, dict) or set(block) != set(EXPECTED_FIELDS):
            raise ScenarioError(f"{path.name}: {key} must have exactly {list(EXPECTED_FIELDS)}")
        expected[regime] = {f: _whole_paise(block[f], f"{key}.{f}") for f in EXPECTED_FIELDS}
    return Scenario(str(raw["id"]), int(requires_phase), rounding, inputs, expected)


def _actual(result: RegimeResult, rounding: str) -> dict[str, int]:
    values = {field: getattr(result, field) for field in EXPECTED_FIELDS}
    if rounding == "drop_paise":
        # The official calculator shows cess and total tax with the paise dropped.
        for field in ("cess_paise", "total_tax_paise"):
            values[field] = values[field] // 100 * 100
    return values


def run_scenario(scenario: Scenario, rules: RuleSet) -> list[str]:
    """Return a list of differences. An empty list means the scenario passes."""
    problems: list[str] = []
    for regime in ("new", "old"):
        result = compute_regime(scenario.inputs, rules, regime)
        actual = _actual(result, scenario.rounding)
        for field in EXPECTED_FIELDS:
            want = scenario.expected[regime][field]
            if actual[field] != want:
                got = actual[field]
                problems.append(f"{scenario.id} {regime} {field}: expected {want}, got {got}")
    return problems
