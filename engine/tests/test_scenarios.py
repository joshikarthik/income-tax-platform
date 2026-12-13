from pathlib import Path

import pytest

from taxengine.rulebook import load_rulebook
from taxengine.scenarios import load_scenario, run_scenario, scenario_phase

REPO_ROOT = Path(__file__).resolve().parents[2]
SCENARIO_FILES = sorted((REPO_ROOT / "docs" / "scenarios").glob("S*.yaml"))
BOOK = load_rulebook(REPO_ROOT / "rules")


def test_scenarios_were_found() -> None:
    assert len(SCENARIO_FILES) >= 7


@pytest.mark.parametrize("path", SCENARIO_FILES, ids=lambda p: p.stem)
def test_scenario(path: Path, request: pytest.FixtureRequest) -> None:
    phase = scenario_phase(path)
    if phase > 4:
        request.applymarker(pytest.mark.xfail(strict=True, reason=f"needs engine phase {phase}"))
    scenario = load_scenario(path)
    # The right rule set is chosen from the scenario's own year, never assumed.
    rules = BOOK.for_year(scenario.income_year)
    assert run_scenario(scenario, rules) == []


def test_old_scenarios_are_filed_under_the_income_year_of_their_assessment_year() -> None:
    s01 = load_scenario(REPO_ROOT / "docs" / "scenarios" / "S01-salaried-15-lakh.yaml")
    assert s01.income_year == "2025-26"  # its assessment_year is 2026-27


def test_every_rule_year_has_at_least_one_scenario() -> None:
    years_with_scenarios = {load_scenario(path).income_year for path in SCENARIO_FILES}
    assert set(BOOK.known_years()) <= years_with_scenarios, (
        f"rule years without a scenario: {sorted(set(BOOK.known_years()) - years_with_scenarios)}"
    )
