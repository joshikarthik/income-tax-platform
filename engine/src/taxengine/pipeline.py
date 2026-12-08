"""The tax pipeline for one resident individual below 60, salary and other income only.

Stages: income, deductions, taxable income, slab tax, rebate, cess, total.
This module imports nothing from Firebase or any web code. It only does arithmetic.
"""

from dataclasses import dataclass, field

from taxengine.money import format_inr, percent_of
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
    """Section 87A rebate, including marginal relief where the rules allow it."""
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

    taxable = gross_total - allowed
    steps.append(
        TraceStep(
            "Taxable income",
            "gross total income - deductions",
            f"{format_inr(gross_total)} minus deductions {format_inr(allowed)}.",
            taxable,
        )
    )
    if taxable > rules.max_supported_taxable_income_paise:
        raise UnsupportedIncomeError(
            f"taxable income {format_inr(taxable)} is above what this engine supports "
            "(surcharge is not implemented)"
        )

    tax = slab_tax(taxable, regime.slabs)
    steps.append(
        TraceStep("Slab tax", f"{where}.slabs", "Each band of income taxed at its own rate.", tax)
    )

    rebate = rebate_amount(taxable, tax, regime)
    steps.append(
        TraceStep(
            "Rebate (section 87A)",
            f"{where}.rebate",
            f"Limit {format_inr(regime.rebate.income_limit_paise)}, "
            f"maximum {format_inr(regime.rebate.max_paise)}, "
            f"marginal relief {'on' if regime.rebate.marginal_relief else 'off'}.",
            rebate,
        )
    )

    after_rebate = tax - rebate
    steps.append(
        TraceStep("Tax after rebate", "slab tax - rebate", "Tax before cess.", after_rebate)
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

    return RegimeResult(
        regime=regime_name,
        taxable_income_paise=taxable,
        slab_tax_paise=tax,
        rebate_paise=rebate,
        tax_after_rebate_paise=after_rebate,
        cess_paise=cess,
        total_tax_paise=total,
        trace=tuple(steps),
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
