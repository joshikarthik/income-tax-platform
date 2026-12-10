from pathlib import Path

import pytest

from taxengine.pipeline import TaxpayerInputs, compare_regimes
from taxengine.rules import RuleSet, load_rules
from taxengine.synthetic import generate

REPO_ROOT = Path(__file__).resolve().parents[2]
KINDS = {
    "salary",
    "basic_salary",
    "other_income",
    "stcg_equity",
    "ltcg_equity",
    "deduction",
    "tds",
    "advance_tax",
}


@pytest.fixture(scope="module")
def rules() -> RuleSet:
    return load_rules(REPO_ROOT / "rules" / "fy2025-26.yaml")


def test_same_seed_gives_the_same_people(rules: RuleSet) -> None:
    assert generate(5, 7, rules) == generate(5, 7, rules)


def test_different_seeds_give_different_people(rules: RuleSet) -> None:
    assert generate(5, 1, rules) != generate(5, 2, rules)


def test_the_requested_number_is_returned_with_fake_names(rules: RuleSet) -> None:
    people = generate(12, 3, rules)
    assert len(people) == 12
    assert all(p["profile"]["displayName"].startswith("Demo Taxpayer") for p in people)
    assert len({p["id"] for p in people}) == 12


def test_every_entry_and_document_has_the_shape_the_database_rules_expect(
    rules: RuleSet,
) -> None:
    for person in generate(30, 5, rules):
        for entry in person["entries"]:
            assert entry["kind"] in KINDS
            assert isinstance(entry["amountPaise"], int) and entry["amountPaise"] > 0
            assert set(entry) <= {"kind", "amountPaise", "label", "section"}
        for document in person["documents"]:
            assert len(document["sha256"]) == 64
            assert document["status"] == "pending"
            assert document["sizeBytes"] > 0


def test_every_generated_taxpayer_can_be_computed_in_both_regimes(rules: RuleSet) -> None:
    for person in generate(40, 11, rules):
        amounts = {
            e["kind"]: e["amountPaise"] for e in person["entries"] if e["kind"] != "deduction"
        }
        deductions = {
            e["section"]: e["amountPaise"] for e in person["entries"] if e["kind"] == "deduction"
        }
        inputs = TaxpayerInputs(
            salary_gross_paise=amounts.get("salary", 0),
            other_income_paise=amounts.get("other_income", 0),
            deductions_paise=deductions,
            basic_salary_paise=amounts.get("basic_salary", 0),
            stcg_equity_paise=amounts.get("stcg_equity", 0),
            ltcg_equity_paise=amounts.get("ltcg_equity", 0),
            tds_paise=amounts.get("tds", 0),
        )
        comparison = compare_regimes(inputs, rules)
        assert comparison.new.total_tax_paise >= 0
