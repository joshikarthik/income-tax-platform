from pathlib import Path

import pytest

from taxengine.pipeline import TaxpayerInputs, UnsupportedIncomeError, compute_regime
from taxengine.rules import RuleSet, load_rules

REPO_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def rules() -> RuleSet:
    return load_rules(REPO_ROOT / "rules" / "fy2025-26.yaml")


def rupees(amount: int) -> int:
    return amount * 100


def test_long_term_gain_inside_the_exemption_is_not_taxed(rules: RuleSet) -> None:
    inputs = TaxpayerInputs(salary_gross_paise=rupees(1_000_000), ltcg_equity_paise=rupees(100_000))
    result = compute_regime(inputs, rules, "new")
    assert result.special_rate_tax_paise == 0
    assert result.taxable_income_paise == rupees(925_000)


def test_long_term_gain_above_the_exemption_is_taxed_at_12_5_percent(rules: RuleSet) -> None:
    inputs = TaxpayerInputs(salary_gross_paise=rupees(1_000_000), ltcg_equity_paise=rupees(200_000))
    result = compute_regime(inputs, rules, "new")
    # Taxable gain is 2,00,000 - 1,25,000 = 75,000; 12.5% of that is 9,375.
    assert result.special_rate_tax_paise == rupees(9_375)
    assert result.taxable_income_paise == rupees(1_000_000)
    # New regime: the rebate covers the slab tax of 32,500 but not the gains tax.
    assert result.slab_tax_paise == rupees(32_500)
    assert result.rebate_paise == rupees(32_500)
    assert result.tax_after_rebate_paise == rupees(9_375)


def test_short_term_gain_is_taxed_at_20_percent(rules: RuleSet) -> None:
    inputs = TaxpayerInputs(salary_gross_paise=rupees(1_000_000), stcg_equity_paise=rupees(100_000))
    new = compute_regime(inputs, rules, "new")
    assert new.special_rate_tax_paise == rupees(20_000)
    assert new.tax_after_rebate_paise == rupees(20_000)
    assert new.total_tax_paise == rupees(20_800)
    old = compute_regime(inputs, rules, "old")
    # Slab tax on 9,50,000 is 1,02,500; no rebate above Rs 5 lakh; plus 20,000.
    assert old.tax_after_rebate_paise == rupees(122_500)
    assert old.total_tax_paise == rupees(127_400)


def test_old_regime_rebate_can_cover_gains_tax_when_the_rules_say_so(rules: RuleSet) -> None:
    inputs = TaxpayerInputs(salary_gross_paise=rupees(450_000), ltcg_equity_paise=rupees(200_000))
    result = compute_regime(inputs, rules, "old")
    # Slab tax 7,500 + gains tax 9,375 = 16,875; total income 4,75,000 is within Rs 5 lakh.
    assert result.rebate_paise == rupees(12_500)
    assert result.tax_after_rebate_paise == rupees(4_375)


def test_gains_with_income_below_the_basic_exemption_are_refused(rules: RuleSet) -> None:
    inputs = TaxpayerInputs(salary_gross_paise=rupees(300_000), stcg_equity_paise=rupees(100_000))
    with pytest.raises(UnsupportedIncomeError):
        compute_regime(inputs, rules, "new")


def test_deductions_cannot_reduce_capital_gains(rules: RuleSet) -> None:
    inputs = TaxpayerInputs(
        salary_gross_paise=rupees(800_000),
        stcg_equity_paise=rupees(100_000),
        deductions_paise={"80C": rupees(150_000)},
    )
    result = compute_regime(inputs, rules, "old")
    # Normal income 7,50,000 - 1,50,000 = 6,00,000, plus the full 1,00,000 gain.
    assert result.taxable_income_paise == rupees(700_000)
