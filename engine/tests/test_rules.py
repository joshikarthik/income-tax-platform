from pathlib import Path

import pytest
import yaml

from taxengine.rules import RulesError, load_rules

REPO_ROOT = Path(__file__).resolve().parents[2]
RULES_FILE = REPO_ROOT / "rules" / "fy2025-26.yaml"


def test_real_rules_file_loads() -> None:
    rules = load_rules(RULES_FILE)
    assert rules.assessment_year == "2026-27"
    assert rules.cess_percent == 4
    assert rules.regimes["new"].standard_deduction_paise == 7_500_000
    assert rules.regimes["old"].slabs[-1].upto_paise is None
    assert rules.known_sections() == {"80C", "80D", "80TTA"}


def _write_variant(tmp_path: Path, change: str) -> Path:
    data = yaml.safe_load(RULES_FILE.read_text(encoding="utf-8"))
    if change == "no_sources":
        data["sources"] = []
    elif change == "placeholder_link":
        data["sources"][0]["link"] = "PASTE-LINK"
    elif change == "descending_slabs":
        data["regimes"]["new"]["slabs"][2]["upto_paise"] = 1
    elif change == "float_money":
        data["regimes"]["new"]["standard_deduction_paise"] = 75000.5
    elif change == "missing_cess":
        del data["cess_percent"]
    path = tmp_path / "rules.yaml"
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    return path


@pytest.mark.parametrize(
    "change", ["no_sources", "placeholder_link", "descending_slabs", "float_money", "missing_cess"]
)
def test_bad_rules_files_are_rejected(tmp_path: Path, change: str) -> None:
    with pytest.raises(RulesError):
        load_rules(_write_variant(tmp_path, change))
