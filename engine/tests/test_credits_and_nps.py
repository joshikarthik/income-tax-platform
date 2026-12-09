from pathlib import Path

import pytest

from taxengine.pipeline import TaxpayerInputs, compute_regime
from taxengine.rules import RuleSet, load_rules

REPO_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def rules() -> RuleSet:
    return load_rules(REPO_ROOT / "rules" / "fy2025-26.yaml")


def rupees(amount: int) -> int:
    return amount * 100


def test_tax_already_paid_leaves_a_balance_to_pay(rules: RuleSet) -> None:
    inputs = TaxpayerInputs(
        salary_gross_paise=rupees(1_500_000),
        tds_paise=rupees(80_000),
        advance_tax_paise=rupees(10_000),
    )
    result = compute_regime(inputs, rules, "new")
    assert result.total_tax_paise == rupees(97_500)
    assert result.taxes_paid_paise == rupees(90_000)
    assert result.payable_paise == rupees(7_500)
    assert result.refund_paise == 0


def test_tax_paid_above_the_liability_is_a_refund(rules: RuleSet) -> None:
    inputs = TaxpayerInputs(salary_gross_paise=rupees(1_500_000), tds_paise=rupees(100_000))
    result = compute_regime(inputs, rules, "new")
    assert result.payable_paise == 0
    assert result.refund_paise == rupees(2_500)


def test_employer_nps_is_capped_at_14_percent_of_basic_in_the_new_regime(rules: RuleSet) -> None:
    inputs = TaxpayerInputs(
        salary_gross_paise=rupees(1_500_000),
        basic_salary_paise=rupees(800_000),
        deductions_paise={"80CCD2": rupees(150_000)},
    )
    result = compute_regime(inputs, rules, "new")
    # 14% of 8,00,000 is 1,12,000. Taxable: 15,00,000 - 75,000 - 1,12,000 = 13,13,000.
    assert result.taxable_income_paise == rupees(1_313_000)


def test_employer_nps_is_capped_at_10_percent_of_basic_in_the_old_regime(rules: RuleSet) -> None:
    inputs = TaxpayerInputs(
        salary_gross_paise=rupees(1_500_000),
        basic_salary_paise=rupees(800_000),
        deductions_paise={"80CCD2": rupees(150_000)},
    )
    result = compute_regime(inputs, rules, "old")
    # 10% of 8,00,000 is 80,000. Taxable: 15,00,000 - 50,000 - 80,000 = 13,70,000.
    assert result.taxable_income_paise == rupees(1_370_000)
