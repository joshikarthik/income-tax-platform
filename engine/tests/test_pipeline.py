from pathlib import Path

import pytest

from taxengine.pipeline import (
    TaxpayerInputs,
    UnsupportedIncomeError,
    compare_regimes,
    compute_regime,
    rebate_amount,
    slab_tax,
)
from taxengine.rules import RuleSet, load_rules

REPO_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def rules() -> RuleSet:
    return load_rules(REPO_ROOT / "rules" / "fy2025-26.yaml")


def rupees(amount: int) -> int:
    return amount * 100


# Slab tax, values worked out by hand from the slab table.
def test_slab_tax_nil_below_first_slab(rules: RuleSet) -> None:
    assert slab_tax(rupees(400_000), rules.regimes["new"].slabs) == 0


def test_slab_tax_new_regime_eight_lakh(rules: RuleSet) -> None:
    assert slab_tax(rupees(800_000), rules.regimes["new"].slabs) == rupees(20_000)


def test_slab_tax_new_regime_twelve_lakh(rules: RuleSet) -> None:
    assert slab_tax(rupees(1_200_000), rules.regimes["new"].slabs) == rupees(60_000)


def test_slab_tax_new_regime_top_band(rules: RuleSet) -> None:
    # 20,000 + 40,000 + 60,000 + 80,000 + 100,000 + 30% of 1,00,000
    assert slab_tax(rupees(2_500_000), rules.regimes["new"].slabs) == rupees(330_000)


def test_slab_tax_old_regime_ten_lakh(rules: RuleSet) -> None:
    assert slab_tax(rupees(1_000_000), rules.regimes["old"].slabs) == rupees(112_500)


# Rebate, including marginal relief.
def test_rebate_covers_whole_tax_at_the_limit(rules: RuleSet) -> None:
    new = rules.regimes["new"]
    assert rebate_amount(rupees(1_200_000), rupees(60_000), new) == rupees(60_000)


def test_marginal_relief_just_above_limit(rules: RuleSet) -> None:
    new = rules.regimes["new"]
    # Taxable Rs 12,25,000: slab tax 63,750, extra income 25,000, so rebate is 38,750.
    assert rebate_amount(rupees(1_225_000), rupees(63_750), new) == rupees(38_750)


def test_no_marginal_relief_far_above_limit(rules: RuleSet) -> None:
    new = rules.regimes["new"]
    assert rebate_amount(rupees(1_500_000), rupees(93_750), new) == 0


def test_old_regime_has_no_marginal_relief(rules: RuleSet) -> None:
    old = rules.regimes["old"]
    assert rebate_amount(rupees(500_001), rupees(12_500), old) == 0


# Whole regimes.
def test_new_regime_fifteen_lakh_salary(rules: RuleSet) -> None:
    result = compute_regime(TaxpayerInputs(salary_gross_paise=rupees(1_500_000)), rules, "new")
    assert result.taxable_income_paise == rupees(1_425_000)
    assert result.total_tax_paise == rupees(97_500)
    assert len(result.trace) >= 6


def test_old_regime_deduction_is_capped(rules: RuleSet) -> None:
    inputs = TaxpayerInputs(
        salary_gross_paise=rupees(1_200_000), deductions_paise={"80C": rupees(300_000)}
    )
    result = compute_regime(inputs, rules, "old")
    # 12,00,000 - 50,000 standard deduction - 1,50,000 (80C cap)
    assert result.taxable_income_paise == rupees(1_000_000)


def test_new_regime_ignores_old_regime_deductions(rules: RuleSet) -> None:
    inputs = TaxpayerInputs(
        salary_gross_paise=rupees(1_200_000), deductions_paise={"80C": rupees(150_000)}
    )
    assert compute_regime(inputs, rules, "new").taxable_income_paise == rupees(1_125_000)


def test_unknown_deduction_section_is_an_error(rules: RuleSet) -> None:
    inputs = TaxpayerInputs(salary_gross_paise=rupees(900_000), deductions_paise={"80Z": 1})
    with pytest.raises(ValueError):
        compute_regime(inputs, rules, "old")


def test_income_above_supported_limit_is_refused(rules: RuleSet) -> None:
    inputs = TaxpayerInputs(salary_gross_paise=rupees(6_000_000))
    with pytest.raises(UnsupportedIncomeError):
        compute_regime(inputs, rules, "new")


def test_low_salary_never_gives_negative_income(rules: RuleSet) -> None:
    result = compute_regime(TaxpayerInputs(salary_gross_paise=rupees(10_000)), rules, "new")
    assert result.taxable_income_paise == 0
    assert result.total_tax_paise == 0


def test_comparison_picks_the_cheaper_regime(rules: RuleSet) -> None:
    inputs = TaxpayerInputs(salary_gross_paise=rupees(1_500_000))
    comparison = compare_regimes(inputs, rules)
    assert comparison.cheaper == "new"
    assert comparison.saving_paise == rupees(257_400) - rupees(97_500)
