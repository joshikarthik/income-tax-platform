"""Property-based tests: rules that must hold for every input, not just chosen ones.

Hypothesis generates hundreds of random taxpayers per test and shrinks any failure
to the smallest example that breaks the rule.
"""

from pathlib import Path

from hypothesis import assume, given, settings
from hypothesis import strategies as st

from taxengine.pipeline import (
    RegimeResult,
    TaxpayerInputs,
    UnsupportedIncomeError,
    compute_regime,
)
from taxengine.rules import load_rules

REPO_ROOT = Path(__file__).resolve().parents[2]
RULES = load_rules(REPO_ROOT / "rules" / "fy2025-26.yaml")


def compute(inputs: TaxpayerInputs, regime: str) -> RegimeResult:
    """Run the engine, skipping (not failing) inputs the engine openly refuses."""
    try:
        return compute_regime(inputs, RULES, regime)
    except UnsupportedIncomeError:
        assume(False)
        raise


# Keep every generated taxpayer inside what the engine supports (taxable income up to Rs 50 lakh).
salary = st.integers(min_value=0, max_value=3_000_000_00)
small = st.integers(min_value=0, max_value=500_000_00)
regime = st.sampled_from(["new", "old"])


@settings(max_examples=300)
@given(salary=salary, other=small, stcg=small, ltcg=small, regime=regime)
def test_the_parts_add_up(salary: int, other: int, stcg: int, ltcg: int, regime: str) -> None:
    inputs = TaxpayerInputs(
        salary_gross_paise=salary,
        other_income_paise=other,
        stcg_equity_paise=stcg,
        ltcg_equity_paise=ltcg,
    )
    r = compute(inputs, regime)
    assert min(r.slab_tax_paise, r.rebate_paise, r.cess_paise, r.total_tax_paise) >= 0
    assert r.rebate_paise <= r.slab_tax_paise + r.special_rate_tax_paise
    assert r.tax_after_rebate_paise == r.slab_tax_paise + r.special_rate_tax_paise - r.rebate_paise
    assert r.total_tax_paise == r.tax_after_rebate_paise + r.cess_paise
    assert r.total_tax_paise <= salary + other + stcg + ltcg


@settings(max_examples=300)
@given(a=salary, b=salary, other=small, ltcg=small, regime=regime)
def test_more_salary_never_means_less_tax(
    a: int, b: int, other: int, ltcg: int, regime: str
) -> None:
    low, high = sorted((a, b))
    first = compute(
        TaxpayerInputs(salary_gross_paise=low, other_income_paise=other, ltcg_equity_paise=ltcg),
        regime,
    )
    second = compute(
        TaxpayerInputs(salary_gross_paise=high, other_income_paise=other, ltcg_equity_paise=ltcg),
        regime,
    )
    assert first.total_tax_paise <= second.total_tax_paise


@settings(max_examples=300)
@given(salary=salary, a=small, b=small)
def test_a_bigger_deduction_never_raises_old_regime_tax(salary: int, a: int, b: int) -> None:
    low, high = sorted((a, b))
    first = compute(TaxpayerInputs(salary_gross_paise=salary, deductions_paise={"80C": low}), "old")
    second = compute(
        TaxpayerInputs(salary_gross_paise=salary, deductions_paise={"80C": high}), "old"
    )
    assert second.total_tax_paise <= first.total_tax_paise


@settings(max_examples=300)
@given(salary=salary, paid=salary, regime=regime)
def test_payable_and_refund_are_never_both_positive(salary: int, paid: int, regime: str) -> None:
    r = compute(TaxpayerInputs(salary_gross_paise=salary, tds_paise=paid), regime)
    assert r.payable_paise == 0 or r.refund_paise == 0
    assert r.payable_paise - r.refund_paise == r.total_tax_paise - r.taxes_paid_paise
