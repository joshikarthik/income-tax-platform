import copy
from pathlib import Path
from typing import Any

import pytest

from taxengine.filing_rules import FORM_ORDER, load_filing_rules
from taxengine.flow import Flow, load_flow, load_flow_data
from taxengine.guide import NOT_APPLICABLE, NOTICES, build_guide
from taxengine.pipeline import TaxpayerInputs
from taxengine.rulebook import load_rulebook
from taxengine.rules import RulesError
from taxengine.summary import build_summary

REPO_ROOT = Path(__file__).resolve().parents[2]
FLOW_DIR = REPO_ROOT / "docs" / "filing-flow"
RULES = load_rulebook(REPO_ROOT / "rules").for_year("2025-26")
FILING = load_filing_rules(REPO_ROOT / "rules" / "filing-rules.yaml")["2025-26"]
ANSWERS = {d.key: False for form in FILING.forms.values() for d in form.disqualifiers}

# A small flow made up for these tests. Its words mean nothing; only its shape matters.
TEST_FLOW: dict[str, Any] = {
    "form": "ITR-1",
    "manual": {"link": "https://example.org/manual", "date_read": "2026-01-01"},
    "steps": [
        {
            "title": "First",
            "screen": "Screen A",
            "instruction": "Do the first thing.",
            "check": "You see A.",
            "fields": [
                {"portal_label": "Form", "key": "form"},
                {"portal_label": "Year", "key": "income_year"},
            ],
        },
        {
            "title": "Second",
            "screen": "Screen B",
            "instruction": "Do the second thing.",
            "check": "You see B.",
            "fields": [
                {"portal_label": "Gross salary", "key": "salary_gross"},
                {"portal_label": "Section 80C", "key": "deduction_80C"},
                {"portal_label": "TDS", "key": "tds"},
            ],
        },
    ],
}


def _flows() -> dict[str, Flow]:
    result = {}
    for name in FORM_ORDER:
        raw = copy.deepcopy(TEST_FLOW)
        raw["form"] = name
        result[name] = load_flow_data(raw)
    return result


@pytest.mark.parametrize("name", FORM_ORDER)
def test_the_real_flow_files_load_and_name_their_form(name: str) -> None:
    flow = load_flow(FLOW_DIR / f"{name.lower().replace('-', '')}.yaml")
    assert flow.form == name
    assert flow.steps


@pytest.mark.parametrize(
    "change",
    [
        lambda r: r.update(form="ITR-9"),
        lambda r: r["manual"].update(link="the manual"),
        lambda r: r["manual"].update(date_read=""),
        lambda r: r.update(steps=[]),
        lambda r: r["steps"][0].update(instruction="PASTE-FROM-MANUAL"),
        lambda r: r["steps"][0].update(check=""),
        lambda r: r["steps"][0]["fields"][0].update(key="not_a_summary_key"),
        lambda r: r["steps"][0].update(surprise=1),
        lambda r: r.update(extra=1),
    ],
)
def test_a_broken_flow_is_refused(change: Any) -> None:
    raw = copy.deepcopy(TEST_FLOW)
    change(raw)
    with pytest.raises(RulesError):
        load_flow_data(raw)


def test_the_guide_starts_with_both_notices_and_names_the_manual() -> None:
    summary = build_summary(TaxpayerInputs(salary_gross_paise=150_000_000), RULES, FILING, ANSWERS)
    guide = build_guide(summary, _flows())
    assert guide is not None
    assert guide.notices == NOTICES
    assert "not tax advice" in guide.notices[0].lower()
    assert "you file, not this app" in guide.notices[1].lower()
    assert guide.manual_link.startswith("https://")
    assert guide.manual_date_read


def test_the_guide_fills_each_box_from_the_summary() -> None:
    inputs = TaxpayerInputs(salary_gross_paise=150_000_000, tds_paise=10_000_000)
    summary = build_summary(inputs, RULES, FILING, ANSWERS)
    guide = build_guide(summary, _flows())
    assert guide is not None
    values = {f.portal_label: f.value for step in guide.steps for f in step.fields}
    assert values["Gross salary"] == "Rs 15,00,000.00"
    assert values["TDS"] == "Rs 1,00,000.00"
    assert values["Form"] == summary.form
    assert values["Section 80C"] == NOT_APPLICABLE  # nothing claimed
    assert [s.number for s in guide.steps] == [1, 2]
    assert all(step.check for step in guide.steps)


def test_no_guide_when_no_form_fits() -> None:
    answers = dict.fromkeys(ANSWERS, True)
    summary = build_summary(TaxpayerInputs(salary_gross_paise=150_000_000), RULES, FILING, answers)
    assert build_guide(summary, _flows()) is None


def test_no_guide_when_the_chosen_form_has_no_flow() -> None:
    summary = build_summary(TaxpayerInputs(salary_gross_paise=150_000_000), RULES, FILING, ANSWERS)
    assert summary.form is not None
    assert build_guide(summary, {}) is None


def test_the_guide_uses_the_flow_of_the_chosen_form() -> None:
    inputs = TaxpayerInputs(salary_gross_paise=150_000_000, stcg_equity_paise=1_000_000)
    summary = build_summary(inputs, RULES, FILING, ANSWERS)
    guide = build_guide(summary, _flows())
    assert guide is not None
    assert guide.form == summary.form
