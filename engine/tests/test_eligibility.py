from pathlib import Path

import pytest

from taxengine.eligibility import FormFacts, check_form, choose_form
from taxengine.filing_rules import FilingRules, load_filing_rules

REPO_ROOT = Path(__file__).resolve().parents[2]
RULES = load_filing_rules(REPO_ROOT / "rules" / "filing-rules.yaml")
YEARS = sorted(RULES)


def _all_no(rules: FilingRules) -> dict[str, bool]:
    keys = {d.key for form in rules.forms.values() for d in form.disqualifiers}
    return dict.fromkeys(keys, False)


def _facts(income: int = 0, ltcg: int = 0, stcg: int = 0) -> FormFacts:
    return FormFacts(total_income_paise=income, ltcg_equity_paise=ltcg, stcg_equity_paise=stcg)


@pytest.mark.parametrize("year", YEARS)
def test_itr1_total_income_boundary(year: str) -> None:
    rules = RULES[year]
    limit = rules.forms["ITR-1"].max_total_income_paise
    if limit is None:
        pytest.skip("this year's ITR-1 has no total income limit in the rules file")
    answers = _all_no(rules)
    assert check_form(rules.forms["ITR-1"], _facts(income=limit - 1), answers).eligible
    assert check_form(rules.forms["ITR-1"], _facts(income=limit), answers).eligible
    over = check_form(rules.forms["ITR-1"], _facts(income=limit + 1), answers)
    assert not over.eligible
    assert "above the limit" in over.reasons[0]


@pytest.mark.parametrize("year", YEARS)
def test_itr1_long_term_gain_boundary(year: str) -> None:
    rules = RULES[year]
    limit = rules.forms["ITR-1"].max_ltcg_equity_paise
    if limit is None:
        pytest.skip("this year's ITR-1 has no long-term gain limit in the rules file")
    answers = _all_no(rules)
    assert check_form(rules.forms["ITR-1"], _facts(ltcg=limit), answers).eligible
    assert not check_form(rules.forms["ITR-1"], _facts(ltcg=limit + 1), answers).eligible


@pytest.mark.parametrize("year", YEARS)
def test_short_term_gains_follow_the_rules_file(year: str) -> None:
    rules = RULES[year]
    form = rules.forms["ITR-1"]
    result = check_form(form, _facts(stcg=1), _all_no(rules))
    assert result.eligible is form.allows_stcg_equity
    assert check_form(form, _facts(stcg=0), _all_no(rules)).eligible


@pytest.mark.parametrize("year", YEARS)
def test_a_yes_answer_rules_a_form_out_and_a_missing_answer_does_too(year: str) -> None:
    rules = RULES[year]
    form = rules.forms["ITR-1"]
    key = form.disqualifiers[0].key
    answers = _all_no(rules)
    assert check_form(form, _facts(), answers).eligible
    answers[key] = True
    said_yes = check_form(form, _facts(), answers)
    assert not said_yes.eligible
    assert "You answered yes" in said_yes.reasons[0]
    del answers[key]
    unanswered = check_form(form, _facts(), answers)
    assert not unanswered.eligible
    assert "Not answered yet" in unanswered.reasons[0]


@pytest.mark.parametrize("year", YEARS)
def test_itr1_is_preferred_when_both_fit(year: str) -> None:
    rules = RULES[year]
    choice = choose_form(rules, _facts(), _all_no(rules))
    assert choice.chosen == "ITR-1"
    assert [c.form for c in choice.checks] == ["ITR-1", "ITR-2"]


@pytest.mark.parametrize("year", YEARS)
def test_itr2_is_chosen_when_itr1_does_not_fit(year: str) -> None:
    rules = RULES[year]
    choice = choose_form(rules, _facts(stcg=1_000_000_000_000), _all_no(rules))
    # Either ITR-1 allows such a gain (then it stays chosen) or ITR-2 takes over.
    assert choice.chosen in {"ITR-1", "ITR-2"}
    if not rules.forms["ITR-1"].allows_stcg_equity:
        assert choice.chosen == "ITR-2"


@pytest.mark.parametrize("year", YEARS)
def test_no_form_when_nothing_fits(year: str) -> None:
    rules = RULES[year]
    answers = _all_no(rules)
    for form in rules.forms.values():
        for item in form.disqualifiers:
            answers[item.key] = True
    choice = choose_form(rules, _facts(), answers)
    assert choice.chosen is None
    assert all(not c.eligible and c.reasons for c in choice.checks)
