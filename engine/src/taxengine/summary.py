"""The return-ready summary: everything you need in front of you when you sit down to file.

It has nine blocks, always in the same order. Every line has an optional key (a stable name that
the filing guide uses to look the figure up) and either an amount in paise or a short text.
The summary only reads results the engine already produced. It never changes a figure, except to
round for filing as the filing rules say; the exact figure is always shown next to the rounded one.
"""

from collections.abc import Mapping
from dataclasses import dataclass

from taxengine.eligibility import FormChoice, FormFacts, choose_form
from taxengine.filing_rules import FilingRules
from taxengine.money import format_inr, round_to_nearest
from taxengine.pipeline import RegimeResult, TaxpayerInputs, compare_regimes
from taxengine.rules import RuleSet

BLOCK_IDS = (
    "year",
    "form",
    "income",
    "deductions",
    "regimes",
    "tax",
    "taxes_paid",
    "result",
    "checklist",
)

# Keys the filing guide may refer to. "deduction_<section>" keys are allowed as well.
SUMMARY_KEYS = frozenset(
    {
        "income_year",
        "law",
        "assessment_year",
        "form",
        "salary_gross",
        "standard_deduction",
        "salary_income",
        "other_income",
        "stcg_equity",
        "ltcg_equity",
        "deductions_total",
        "tax_new_regime",
        "tax_old_regime",
        "regime_chosen",
        "saving",
        "taxable_income",
        "taxable_income_rounded",
        "slab_tax",
        "special_rate_tax",
        "rebate",
        "tax_after_rebate",
        "cess",
        "total_tax",
        "total_tax_rounded",
        "tds",
        "advance_tax",
        "taxes_paid",
        "payable",
        "refund",
        "payable_exact",
        "refund_exact",
    }
)


def is_known_key(key: str) -> bool:
    return key in SUMMARY_KEYS or key.startswith("deduction_")


@dataclass(frozen=True, slots=True)
class Line:
    label: str
    key: str | None = None
    paise: int | None = None
    text: str | None = None


@dataclass(frozen=True, slots=True)
class Block:
    id: str
    title: str
    lines: tuple[Line, ...]


@dataclass(frozen=True, slots=True)
class ReconciliationNote:
    """What the reconciliation found, if you ran one."""

    matched: int
    flags: int
    statement_tax_total_paise: int


@dataclass(frozen=True, slots=True)
class Summary:
    income_year: str
    form: str | None
    regime: str
    blocks: tuple[Block, ...]
    warnings: tuple[str, ...]
    form_choice: FormChoice


def _money(label: str, key: str, paise: int) -> Line:
    return Line(label=label, key=key, paise=paise)


def _text(label: str, key: str | None, text: str) -> Line:
    return Line(label=label, key=key, text=text)


def _documents(inputs: TaxpayerInputs) -> list[str]:
    documents = ["Form 16 from your employer", "Form 26AS or AIS (tax credit statement)"]
    if inputs.other_income_paise:
        documents.append("Interest certificates from your bank or other payers")
    if inputs.deductions_paise:
        documents.append("Proofs for the deductions you claim (receipts, premium certificates)")
    if inputs.stcg_equity_paise or inputs.ltcg_equity_paise:
        documents.append("Capital gains statement from your broker")
    if inputs.advance_tax_paise:
        documents.append("Challans for advance tax you paid")
    return documents


def build_summary(
    inputs: TaxpayerInputs,
    rules: RuleSet,
    filing: FilingRules,
    answers: Mapping[str, bool],
    reconciliation: ReconciliationNote | None = None,
    regime: str | None = None,
) -> Summary:
    comparison = compare_regimes(inputs, rules)
    if regime is None:
        regime = "old" if comparison.cheaper == "old" else "new"
    chosen: RegimeResult = comparison.old if regime == "old" else comparison.new
    facts = FormFacts(
        total_income_paise=chosen.taxable_income_paise,
        ltcg_equity_paise=inputs.ltcg_equity_paise,
        stcg_equity_paise=inputs.stcg_equity_paise,
    )
    choice = choose_form(filing, facts, answers)
    rounding = filing.rounding

    taxable_rounded = round_to_nearest(chosen.taxable_income_paise, rounding.income_step_paise)
    tax_rounded = round_to_nearest(chosen.total_tax_paise, rounding.tax_step_paise)
    balance = tax_rounded - chosen.taxes_paid_paise
    payable, refund = max(0, balance), max(0, -balance)

    regime_rules = rules.regimes[regime]
    salary_income = max(0, inputs.salary_gross_paise - regime_rules.standard_deduction_paise)
    deduction_lines = [
        _money(
            f"Deduction under section {step.step.removeprefix('Deduction ')}",
            key,
            step.amount_paise,
        )
        for step in chosen.trace
        if step.step.startswith("Deduction ")
        for key in [f"deduction_{step.step.removeprefix('Deduction ')}"]
    ]
    deductions_total = sum(line.paise or 0 for line in deduction_lines)

    form_lines: list[Line] = [_text("Form to use", "form", choice.chosen or "None of ITR-1, ITR-2")]
    for check in choice.checks:
        if check.eligible:
            form_lines.append(_text(check.form, None, "You can use this form."))
        for reason in check.reasons:
            form_lines.append(_text(f"{check.form}: cannot use", None, reason))

    year_lines = [
        _text("Income year", "income_year", rules.income_year),
        _text("Law", "law", rules.law),
    ]
    if rules.assessment_year:
        year_lines.append(_text("Assessment year", "assessment_year", rules.assessment_year))

    paid_lines = [
        _money("Tax deducted at source (TDS)", "tds", inputs.tds_paise),
        _money("Advance tax paid", "advance_tax", inputs.advance_tax_paise),
        _money("Total taxes already paid", "taxes_paid", chosen.taxes_paid_paise),
    ]
    if reconciliation is not None:
        paid_lines.append(
            _text(
                "Reconciliation with the statement",
                None,
                f"{reconciliation.matched} rows match, {reconciliation.flags} need attention.",
            )
        )

    blocks = (
        Block("year", "1. Year and law", tuple(year_lines)),
        Block("form", "2. Which return form", tuple(form_lines)),
        Block(
            "income",
            "3. Income",
            (
                _money("Gross salary", "salary_gross", inputs.salary_gross_paise),
                _money(
                    "Standard deduction",
                    "standard_deduction",
                    regime_rules.standard_deduction_paise,
                ),
                _money("Salary income", "salary_income", salary_income),
                _money("Other income", "other_income", inputs.other_income_paise),
                _money("Short-term gains, listed equity", "stcg_equity", inputs.stcg_equity_paise),
                _money("Long-term gains, listed equity", "ltcg_equity", inputs.ltcg_equity_paise),
            ),
        ),
        Block(
            "deductions",
            "4. Deductions allowed",
            (
                *deduction_lines,
                _money("Total deductions allowed", "deductions_total", deductions_total),
            ),
        ),
        Block(
            "regimes",
            "5. The two regimes",
            (
                _money("Total tax, new regime", "tax_new_regime", comparison.new.total_tax_paise),
                _money("Total tax, old regime", "tax_old_regime", comparison.old.total_tax_paise),
                _text("Regime used for this summary", "regime_chosen", regime),
                _money("Saving by the cheaper regime", "saving", comparison.saving_paise),
            ),
        ),
        Block(
            "tax",
            "6. Tax worked out",
            (
                _money("Total income (exact)", "taxable_income", chosen.taxable_income_paise),
                _money(
                    "Total income for the return (rounded)",
                    "taxable_income_rounded",
                    taxable_rounded,
                ),
                _money("Tax on normal income", "slab_tax", chosen.slab_tax_paise),
                _money("Tax on capital gains", "special_rate_tax", chosen.special_rate_tax_paise),
                _money("Rebate", "rebate", chosen.rebate_paise),
                _money("Tax after rebate", "tax_after_rebate", chosen.tax_after_rebate_paise),
                _money("Health and education cess", "cess", chosen.cess_paise),
                _money("Total tax (exact)", "total_tax", chosen.total_tax_paise),
                _money("Total tax for the return (rounded)", "total_tax_rounded", tax_rounded),
            ),
        ),
        Block("taxes_paid", "7. Taxes already paid", tuple(paid_lines)),
        Block(
            "result",
            "8. Result",
            (
                _money("Tax still to pay (rounded)", "payable", payable),
                _money("Refund due (rounded)", "refund", refund),
                _money("Tax still to pay (exact)", "payable_exact", chosen.payable_paise),
                _money("Refund due (exact)", "refund_exact", chosen.refund_paise),
            ),
        ),
        Block(
            "checklist",
            "9. Documents to have ready",
            tuple(
                _text(f"Document {i}", None, d) for i, d in enumerate(_documents(inputs), start=1)
            ),
        ),
    )

    warnings: list[str] = []
    if choice.chosen is None:
        warnings.append(
            "None of ITR-1 or ITR-2 fits your answers. This tool does not cover other forms."
        )
    if reconciliation is not None and reconciliation.flags:
        warnings.append(
            f"The reconciliation found {reconciliation.flags} difference(s). Resolve them "
            "before relying on the taxes-paid figure."
        )
    warnings.append(
        "Figures are rounded for the return as the filing rules say "
        f"(income to {format_inr(rounding.income_step_paise)}, "
        f"tax to {format_inr(rounding.tax_step_paise)}). The exact figures are shown too."
    )
    return Summary(
        income_year=rules.income_year,
        form=choice.chosen,
        regime=regime,
        blocks=blocks,
        warnings=tuple(warnings),
        form_choice=choice,
    )
