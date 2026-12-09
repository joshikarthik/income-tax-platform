"""The tax pipeline for one resident individual below 60.

Income: salary, other income, and capital gains on listed equity (sections 111A and 112A).
Stages: income, deductions, taxable income, slab tax, special-rate tax, rebate, cess, total,
then tax already paid (TDS and advance tax) to give a balance payable or a refund.
This module imports nothing from Firebase or any web code. It only does arithmetic.
"""

from dataclasses import dataclass, field

from taxengine.money import basis_points_of, format_inr, percent_of
from taxengine.rules import RegimeRules, RuleSet, Slab
from taxengine.trace import TraceStep


class UnsupportedIncomeError(ValueError):
    """The input is outside what this version of the engine can compute."""


@dataclass(frozen=True, slots=True)
class TaxpayerInputs:
    salary_gross_paise: int = 0
    other_income_paise: int = 0
    # Deductions claimed, keyed by section, for example {"80C": 15_000_000}.
    deductions_paise: dict[str, int] = field(default_factory=dict)
    # Basic salary is needed only to cap the employer NPS deduction (80CCD2).
    basic_salary_paise: int = 0
    stcg_equity_paise: int = 0
    ltcg_equity_paise: int = 0
    tds_paise: int = 0
    advance_tax_paise: int = 0


@dataclass(frozen=True, slots=True)
class RegimeResult:
    regime: str
    taxable_income_paise: int
    slab_tax_paise: int
    rebate_paise: int
    tax_after_rebate_paise: int
    cess_paise: int
    total_tax_paise: int
    trace: tuple[TraceStep, ...]
    special_rate_tax_paise: int = 0
    taxes_paid_paise: int = 0
    payable_paise: int = 0
    refund_paise: int = 0


@dataclass(frozen=True, slots=True)
class Comparison:
    new: RegimeResult
    old: RegimeResult
    cheaper: str  # "new", "old" or "same"
    saving_paise: int


def slab_tax(taxable_paise: int, slabs: tuple[Slab, ...]) -> int:
    """Tax each band of income at its own rate and add the bands up."""
    tax = 0
    lower = 0
    for slab in slabs:
        upper = taxable_paise if slab.upto_paise is None else min(taxable_paise, slab.upto_paise)
        if upper > lower:
            tax += percent_of(upper - lower, slab.rate_percent)
        if slab.upto_paise is None or taxable_paise <= slab.upto_paise:
            break
        lower = slab.upto_paise
    return tax


def rebate_amount(taxable_paise: int, slab_tax_paise: int, regime: RegimeRules) -> int:
    """Section 87A rebate, including marginal relief where the rules allow it.

    taxable_paise is the total income used for the limit test (gains included);
    slab_tax_paise is the tax the rebate is allowed to reduce.
    """
    rebate = regime.rebate
    if taxable_paise <= rebate.income_limit_paise:
        return min(slab_tax_paise, rebate.max_paise)
    if rebate.marginal_relief:
        excess = taxable_paise - rebate.income_limit_paise
        return max(0, slab_tax_paise - excess)
    return 0


def compute_regime(inputs: TaxpayerInputs, rules: RuleSet, regime_name: str) -> RegimeResult:
    regime = rules.regimes[regime_name]
    where = f"regimes.{regime_name}"
    unknown = set(inputs.deductions_paise) - rules.known_sections()
    if unknown:
        raise ValueError(f"no rule for deduction section(s): {sorted(unknown)}")

    steps: list[TraceStep] = []

    salary = max(0, inputs.salary_gross_paise - regime.standard_deduction_paise)
    steps.append(
        TraceStep(
            "Salary income",
            f"{where}.standard_deduction_paise",
            f"Gross salary {format_inr(inputs.salary_gross_paise)} minus standard deduction "
            f"{format_inr(regime.standard_deduction_paise)}, never below zero.",
            salary,
        )
    )

    gross_total = salary + inputs.other_income_paise
    steps.append(
        TraceStep(
            "Gross total income",
            "salary income + other income",
            f"Salary income plus other income {format_inr(inputs.other_income_paise)}.",
            gross_total,
        )
    )

    allowed = 0
    for section in sorted(inputs.deductions_paise):
        claimed = inputs.deductions_paise[section]
        if section == "80CCD2":
            cap: int | None = percent_of(
                inputs.basic_salary_paise, regime.employer_nps_percent_of_basic
            )
        else:
            cap = regime.deduction_caps_paise.get(section)
        if cap is None:
            granted = 0
            detail = f"Section {section} is not allowed in the {regime_name} regime."
        else:
            granted = min(claimed, cap)
            detail = f"Claimed {format_inr(claimed)}, cap {format_inr(cap)}."
        allowed += granted
        steps.append(
            TraceStep(
                f"Deduction {section}", f"{where}.deduction_caps_paise.{section}", detail, granted
            )
        )
    allowed = min(allowed, gross_total)

    # Deductions reduce only normal income, never the gains taxed at special rates.
    normal_taxable = gross_total - allowed
    steps.append(
        TraceStep(
            "Taxable normal income",
            "gross total income - deductions",
            f"{format_inr(gross_total)} minus deductions {format_inr(allowed)}.",
            normal_taxable,
        )
    )

    gains = rules.capital_gains
    stcg = inputs.stcg_equity_paise
    ltcg_taxable = max(0, inputs.ltcg_equity_paise - gains.ltcg_equity_exemption_paise)
    zero_rate_limit = regime.slabs[0].upto_paise or 0  # top of the first (0%) slab
    if (stcg > 0 or ltcg_taxable > 0) and normal_taxable < zero_rate_limit:
        raise UnsupportedIncomeError(
            "capital gains with normal income below the basic exemption limit need the "
            "basic exemption adjustment, which this engine does not implement"
        )
    special_tax = basis_points_of(stcg, gains.stcg_equity_rate_basis_points) + basis_points_of(
        ltcg_taxable, gains.ltcg_equity_rate_basis_points
    )
    if stcg or inputs.ltcg_equity_paise:
        steps.append(
            TraceStep(
                "Tax on capital gains",
                "capital_gains",
                f"Short-term gain {format_inr(stcg)} at "
                f"{gains.stcg_equity_rate_basis_points / 100}%; long-term gain "
                f"{format_inr(inputs.ltcg_equity_paise)} less exemption "
                f"{format_inr(gains.ltcg_equity_exemption_paise)} leaves "
                f"{format_inr(ltcg_taxable)} at {gains.ltcg_equity_rate_basis_points / 100}%.",
                special_tax,
            )
        )

    taxable = normal_taxable + stcg + ltcg_taxable
    steps.append(
        TraceStep(
            "Total taxable income",
            "normal income + taxed gains",
            f"{format_inr(normal_taxable)} plus gains {format_inr(stcg + ltcg_taxable)}.",
            taxable,
        )
    )
    if taxable > rules.max_supported_taxable_income_paise:
        raise UnsupportedIncomeError(
            f"taxable income {format_inr(taxable)} is above what this engine supports "
            "(surcharge is not implemented)"
        )

    tax = slab_tax(normal_taxable, regime.slabs)
    steps.append(
        TraceStep("Slab tax", f"{where}.slabs", "Each band of income taxed at its own rate.", tax)
    )

    rebatable = tax + (special_tax if regime.rebate.applies_to_special_rate_tax else 0)
    rebate = rebate_amount(taxable, rebatable, regime)
    steps.append(
        TraceStep(
            "Rebate (section 87A)",
            f"{where}.rebate",
            f"Limit {format_inr(regime.rebate.income_limit_paise)}, "
            f"maximum {format_inr(regime.rebate.max_paise)}, "
            f"marginal relief {'on' if regime.rebate.marginal_relief else 'off'}, "
            f"covers gains tax {'yes' if regime.rebate.applies_to_special_rate_tax else 'no'}.",
            rebate,
        )
    )

    after_rebate = tax + special_tax - rebate
    steps.append(
        TraceStep(
            "Tax after rebate",
            "slab tax + gains tax - rebate",
            "Tax before cess.",
            after_rebate,
        )
    )

    cess = percent_of(after_rebate, rules.cess_percent)
    steps.append(
        TraceStep(
            "Health and education cess",
            "cess_percent",
            f"{rules.cess_percent}% of tax after rebate.",
            cess,
        )
    )

    total = after_rebate + cess
    steps.append(TraceStep("Total tax", "tax after rebate + cess", "Tax plus cess.", total))

    paid = inputs.tds_paise + inputs.advance_tax_paise
    payable = max(0, total - paid)
    refund = max(0, paid - total)
    steps.append(
        TraceStep(
            "Balance",
            "total tax - TDS - advance tax",
            f"Paid {format_inr(paid)} (TDS {format_inr(inputs.tds_paise)}, advance tax "
            f"{format_inr(inputs.advance_tax_paise)}). "
            + (f"Refund {format_inr(refund)}." if refund else f"Payable {format_inr(payable)}."),
            payable - refund,
        )
    )

    return RegimeResult(
        regime=regime_name,
        taxable_income_paise=taxable,
        slab_tax_paise=tax,
        rebate_paise=rebate,
        tax_after_rebate_paise=after_rebate,
        cess_paise=cess,
        total_tax_paise=total,
        trace=tuple(steps),
        special_rate_tax_paise=special_tax,
        taxes_paid_paise=paid,
        payable_paise=payable,
        refund_paise=refund,
    )


def compare_regimes(inputs: TaxpayerInputs, rules: RuleSet) -> Comparison:
    new = compute_regime(inputs, rules, "new")
    old = compute_regime(inputs, rules, "old")
    if new.total_tax_paise < old.total_tax_paise:
        cheaper, saving = "new", old.total_tax_paise - new.total_tax_paise
    elif old.total_tax_paise < new.total_tax_paise:
        cheaper, saving = "old", new.total_tax_paise - old.total_tax_paise
    else:
        cheaper, saving = "same", 0
    return Comparison(new=new, old=old, cheaper=cheaper, saving_paise=saving)
