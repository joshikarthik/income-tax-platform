from pathlib import Path

import pytest

from taxengine.__main__ import main
from taxengine.scenarios import ScenarioError, load_scenario

REPO_ROOT = Path(__file__).resolve().parents[2]
S01 = REPO_ROOT / "docs" / "scenarios" / "S01-salaried-15-lakh.yaml"


def test_cli_prints_both_regimes_and_the_cheaper_one(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["taxengine", str(S01)]) == 0
    output = capsys.readouterr().out
    assert "=== NEW REGIME ===" in output
    assert "=== OLD REGIME ===" in output
    assert "The new regime is cheaper by" in output


def test_cli_without_a_file_prints_usage(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["taxengine"]) == 2
    assert "usage" in capsys.readouterr().out


def test_loader_rejects_an_input_it_does_not_understand(tmp_path: Path) -> None:
    text = S01.read_text(encoding="utf-8").replace(
        "other_income_paise: 0", "other_income_paise: 0\n  bonus_paise: 5"
    )
    bad = tmp_path / "S99-bad.yaml"
    bad.write_text(text, encoding="utf-8")
    with pytest.raises(ScenarioError):
        load_scenario(bad)


def test_loader_rejects_a_missing_expected_field(tmp_path: Path) -> None:
    text = S01.read_text(encoding="utf-8").replace("  cess_paise: 375000\n", "")
    bad = tmp_path / "S99-bad.yaml"
    bad.write_text(text, encoding="utf-8")
    with pytest.raises(ScenarioError):
        load_scenario(bad)


def test_a_scenario_can_name_its_income_year_directly(tmp_path: Path) -> None:
    text = S01.read_text(encoding="utf-8").replace(
        'assessment_year: "2026-27"', 'income_year: "2026-27"'
    )
    path = tmp_path / "S99.yaml"
    path.write_text(text, encoding="utf-8")
    assert load_scenario(path).income_year == "2026-27"


def test_a_scenario_without_any_year_is_refused(tmp_path: Path) -> None:
    text = S01.read_text(encoding="utf-8").replace('assessment_year: "2026-27"\n', "")
    path = tmp_path / "S99.yaml"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(ScenarioError, match="income_year"):
        load_scenario(path)
