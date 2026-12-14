from pathlib import Path
from typing import Any

import pytest
import yaml

from taxengine.filing_rules import FORM_ORDER, load_filing_data, load_filing_rules
from taxengine.rulebook import load_rulebook
from taxengine.rules import RulesError

REPO_ROOT = Path(__file__).resolve().parents[2]
FILING_FILE = REPO_ROOT / "rules" / "filing-rules.yaml"


def _raw() -> dict[str, Any]:
    loaded: dict[str, Any] = yaml.safe_load(FILING_FILE.read_text(encoding="utf-8"))
    return loaded


def test_the_real_file_loads_and_has_both_forms_for_every_year() -> None:
    rules = load_filing_rules(FILING_FILE)
    for year in rules:
        assert set(rules[year].forms) == set(FORM_ORDER)


@pytest.mark.xfail(
    strict=True,
    reason="No ITR forms for Tax Year 2026-27 are published yet. "
    "Remove this mark when rules/filing-rules.yaml gets a 2026-27 block.",
)
def test_every_rule_year_has_filing_rules() -> None:
    filing_years = set(load_filing_rules(FILING_FILE))
    assert set(load_rulebook(REPO_ROOT / "rules").known_years()) <= filing_years


def test_a_null_limit_means_no_limit() -> None:
    raw = _raw()
    first_year = next(iter(raw["years"]))
    raw["years"][first_year]["forms"]["ITR-1"]["max_total_income_paise"] = None
    rules = load_filing_data(raw)
    assert rules[first_year].forms["ITR-1"].max_total_income_paise is None


@pytest.mark.parametrize(
    "change",
    [
        lambda y: y["forms"]["ITR-1"].update(max_total_income_paise=-1),
        lambda y: y["forms"]["ITR-1"].update(max_total_income_paise=1.5),
        lambda y: y["forms"]["ITR-1"].update(allows_stcg_equity="no"),
        lambda y: y["forms"]["ITR-1"].update(unexpected=1),
        lambda y: y["forms"].pop("ITR-2"),
        lambda y: y["rounding"].update(tax_step_paise=0),
        lambda y: y.update(sources=[]),
        lambda y: y["sources"][0].update(link="see the instructions"),
        lambda y: y["sources"][0].update(date_read=""),
        lambda y: y["forms"]["ITR-1"]["disqualifiers"][0].update(question="PASTE-QUESTION"),
        lambda y: y["forms"]["ITR-1"]["disqualifiers"].append(
            dict(y["forms"]["ITR-1"]["disqualifiers"][0])
        ),
    ],
)
def test_a_broken_file_is_refused(change: Any) -> None:
    raw = _raw()
    change(raw["years"][next(iter(raw["years"]))])
    with pytest.raises(RulesError):
        load_filing_data(raw)


def test_a_file_without_years_is_refused() -> None:
    with pytest.raises(RulesError, match="years"):
        load_filing_data({"something": 1})
