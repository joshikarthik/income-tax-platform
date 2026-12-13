import shutil
from pathlib import Path

import pytest
import yaml

from taxengine.rulebook import (
    UnknownYearError,
    income_year_of_assessment_year,
    load_rulebook,
)
from taxengine.rules import RulesError

REPO_ROOT = Path(__file__).resolve().parents[2]
RULES_DIR = REPO_ROOT / "rules"


def _copy_as(tmp_path: Path, name: str, income_year: str, law: str) -> None:
    data = yaml.safe_load((RULES_DIR / "fy2025-26.yaml").read_text(encoding="utf-8"))
    data["income_year"] = income_year
    data["law"] = law
    if law.endswith("2025"):
        del data["assessment_year"]
    (tmp_path / name).write_text(yaml.safe_dump(data), encoding="utf-8")


def test_assessment_year_maps_to_the_income_year_before_it() -> None:
    assert income_year_of_assessment_year("2026-27") == "2025-26"
    assert income_year_of_assessment_year("2000-01") == "1999-00"
    with pytest.raises(ValueError, match="assessment year"):
        income_year_of_assessment_year("2026")


def test_the_book_picks_the_rule_set_for_the_year(tmp_path: Path) -> None:
    _copy_as(tmp_path, "fy2025-26.yaml", "2025-26", "Income-tax Act, 1961")
    _copy_as(tmp_path, "ty2026-27.yaml", "2026-27", "Income-tax Act, 2025")
    book = load_rulebook(tmp_path)
    assert book.known_years() == ["2025-26", "2026-27"]
    assert book.for_year("2025-26").law == "Income-tax Act, 1961"
    assert book.for_year("2026-27").law == "Income-tax Act, 2025"


def test_an_unknown_year_says_which_years_exist(tmp_path: Path) -> None:
    _copy_as(tmp_path, "fy2025-26.yaml", "2025-26", "Income-tax Act, 1961")
    with pytest.raises(UnknownYearError, match="2025-26"):
        load_rulebook(tmp_path).for_year("2030-31")


def test_a_file_name_must_match_the_year_inside_it(tmp_path: Path) -> None:
    _copy_as(tmp_path, "fy2025-26.yaml", "2026-27", "Income-tax Act, 1961")
    with pytest.raises(RulesError, match="file name"):
        load_rulebook(tmp_path)


def test_two_files_for_the_same_year_are_refused(tmp_path: Path) -> None:
    _copy_as(tmp_path, "fy2025-26.yaml", "2025-26", "Income-tax Act, 1961")
    shutil.copy(tmp_path / "fy2025-26.yaml", tmp_path / "ty2025-26.yaml")
    with pytest.raises(RulesError, match="twice"):
        load_rulebook(tmp_path)


def test_the_real_rules_folder_has_both_years_under_the_right_law() -> None:
    book = load_rulebook(RULES_DIR)
    assert "2025-26" in book.known_years()
    assert "2026-27" in book.known_years()
    assert book.for_year("2025-26").law == "Income-tax Act, 1961"
    assert book.for_year("2026-27").law == "Income-tax Act, 2025"
    assert book.for_year("2026-27").assessment_year is None
