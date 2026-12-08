from pathlib import Path

import pytest

from taxengine.rules import load_rules
from taxengine.scenarios import load_scenario, run_scenario, scenario_phase

REPO_ROOT = Path(__file__).resolve().parents[2]
SCENARIO_FILES = sorted((REPO_ROOT / "docs" / "scenarios").glob("S*.yaml"))
RULES = load_rules(REPO_ROOT / "rules" / "fy2025-26.yaml")


def test_scenarios_were_found() -> None:
    assert len(SCENARIO_FILES) >= 7


@pytest.mark.parametrize("path", SCENARIO_FILES, ids=lambda p: p.stem)
def test_scenario(path: Path, request: pytest.FixtureRequest) -> None:
    phase = scenario_phase(path)
    if phase > 3:
        request.applymarker(pytest.mark.xfail(strict=True, reason=f"needs engine phase {phase}"))
    scenario = load_scenario(path)
    assert run_scenario(scenario, RULES) == []
