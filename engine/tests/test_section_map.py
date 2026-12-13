from pathlib import Path

import pytest
import yaml

from taxengine.rulebook import load_rulebook
from taxengine.rules import RulesError
from taxengine.section_map import load_section_map

REPO_ROOT = Path(__file__).resolve().parents[2]
RULES_DIR = REPO_ROOT / "rules"

GOOD = {
    "concepts": {
        "80C": {
            "label": "Investments such as PPF and ELSS",
            "ita1961": "80C",
            "ita2025": "999",
            "source": {"link": "https://www.incometaxindia.gov.in/", "date_read": "2026-12-12"},
        }
    }
}


def _write(tmp_path: Path, data: object) -> Path:
    path = tmp_path / "section-map.yaml"
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    return path


def test_a_good_map_loads(tmp_path: Path) -> None:
    mapping = load_section_map(_write(tmp_path, GOOD))
    assert mapping["80C"].ita1961 == "80C"
    assert mapping["80C"].ita2025 == "999"


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("ita2025", "PASTE-FROM-OFFICIAL-TABLE"),
        ("ita2025", ""),
        ("ita1961", ""),
        ("label", ""),
    ],
)
def test_empty_or_placeholder_entries_are_refused(tmp_path: Path, field: str, value: str) -> None:
    data = yaml.safe_load(yaml.safe_dump(GOOD))
    data["concepts"]["80C"][field] = value
    with pytest.raises(RulesError, match="80C"):
        load_section_map(_write(tmp_path, data))


def test_a_source_needs_a_real_link_and_a_date(tmp_path: Path) -> None:
    data = yaml.safe_load(yaml.safe_dump(GOOD))
    data["concepts"]["80C"]["source"] = {"link": "see the official table", "date_read": ""}
    with pytest.raises(RulesError, match="source"):
        load_section_map(_write(tmp_path, data))


def test_every_deduction_the_rules_use_has_an_entry_in_both_acts() -> None:
    mapping = load_section_map(RULES_DIR / "section-map.yaml")
    for year, rules in load_rulebook(RULES_DIR).years.items():
        for section in rules.known_sections():
            assert section in mapping, f"{year}: section {section} has no entry in section-map.yaml"
