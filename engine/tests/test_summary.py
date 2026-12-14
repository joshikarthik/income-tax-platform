from pathlib import Path

from hypothesis import given
from hypothesis import strategies as st

from taxengine.filing_rules import FilingRules, load_filing_rules
from taxengine.money import PAISE_PER_RUPEE
from taxengine.pipeline import TaxpayerInputs, compare_regimes
from taxengine.rulebook import load_rulebook
from taxengine.summary import (
    BLOCK_IDS,
    Line,
    ReconciliationNote,
    Summary,
    build_summary,
    is_known_key,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
BOOK = load_rulebook(REPO_ROOT / "rules")
FILING = load_filing_rules(REPO_ROOT / "rules" / "filing-rules.yaml")
YEAR = "2025-26"
RULES = BOOK.for_year(YEAR)


def _answers(filing: FilingRules) -> dict[str, bool]:
    keys = {d.key for form in filing.forms.values() for d in form.disqualifiers}
    return dict.fromkeys(keys, False)


def _summary(
    inputs: TaxpayerInputs,
    answers: dict[str, bool] | None = None,
    reconciliation: ReconciliationNote | None = None,
    regime: str | None = None,
) -> Summary:
    filing = FILING[YEAR]
    return build_summary(inputs, RULES, filing, answers or _answers(filing), reconciliation, regime)


def _line(summary: Summary, key: str) -> Line:
    for block in summary.blocks:
        for line in block.lines:
            if line.key == key:
                return line
    raise AssertionError(f"no line with key {key}")


SALARIED = TaxpayerInputs(
    salary_gross_paise=150_000_000,
    tds_paise=10_000_000,
    deductions_paise={"80C": 15_000_000},
)


def test_there_are_nine_blocks_in_a_fixed_order() -> None:
    assert tuple(block.id for block in _summary(SALARIED).blocks) == BLOCK_IDS
    assert len(BLOCK_IDS) == 9


def test_the_summary_shows_the_engines_exact_figures_unchanged() -> None:
    summary = _summary(SALARIED)
    comparison = compare_regimes(SALARIED, RULES)
    chosen = comparison.old if summary.regime == "old" else comparison.new
    assert _line(summary, "total_tax").paise == chosen.total_tax_paise
    assert _line(summary, "taxable_income").paise == chosen.taxable_income_paise
    assert _line(summary, "payable_exact").paise == chosen.payable_paise
    assert _line(summary, "refund_exact").paise == chosen.refund_paise


def test_the_cheaper_regime_is_used_unless_one_is_asked_for() -> None:
    summary = _summary(SALARIED)
    comparison = compare_regimes(SALARIED, RULES)
    assert summary.regime == ("old" if comparison.cheaper == "old" else "new")
    forced = _summary(SALARIED, regime="old")
    assert forced.regime == "old"
    assert _line(forced, "regime_chosen").text == "old"


@given(
    salary=st.integers(0, 400_000_000),
    tds=st.integers(0, 50_000_000),
)
def test_rounded_figures_are_close_and_the_balance_adds_up(salary: int, tds: int) -> None:
    inputs = TaxpayerInputs(salary_gross_paise=salary, tds_paise=tds)
    summary = _summary(inputs)
    step_tax = FILING[YEAR].rounding.tax_step_paise
    step_income = FILING[YEAR].rounding.income_step_paise
    exact_tax = _line(summary, "total_tax").paise
    rounded_tax = _line(summary, "total_tax_rounded").paise
    assert exact_tax is not None and rounded_tax is not None
    assert rounded_tax % step_tax == 0
    assert abs(rounded_tax - exact_tax) * 2 <= step_tax
    rounded_income = _line(summary, "taxable_income_rounded").paise
    assert rounded_income is not None and rounded_income % step_income == 0
    payable = _line(summary, "payable").paise
    refund = _line(summary, "refund").paise
    paid = _line(summary, "taxes_paid").paise
    assert payable is not None and refund is not None and paid is not None
    assert payable - refund == rounded_tax - paid
    assert payable == 0 or refund == 0


def test_every_line_key_is_a_known_key_and_unique() -> None:
    summary = _summary(SALARIED)
    keys = [line.key for block in summary.blocks for line in block.lines if line.key]
    assert len(keys) == len(set(keys))
    assert all(is_known_key(key) for key in keys)


def test_deductions_appear_as_lines_named_after_their_section() -> None:
    summary = _summary(SALARIED, regime="old")
    assert _line(summary, "deduction_80C").paise == 15_000_000
    assert _line(summary, "deductions_total").paise == 15_000_000


def test_a_disqualifying_answer_leaves_no_form_and_says_so() -> None:
    answers = {k: True for k in _answers(FILING[YEAR])}
    summary = _summary(SALARIED, answers=answers)
    assert summary.form is None
    assert any("None of ITR-1 or ITR-2" in w for w in summary.warnings)


def test_unanswered_questions_leave_no_form() -> None:
    summary = _summary(SALARIED, answers={"__nothing__": False})
    assert summary.form is None


def test_a_reconciliation_with_flags_adds_a_warning_and_a_line() -> None:
    note = ReconciliationNote(matched=2, flags=3, statement_tax_total_paise=1)
    summary = _summary(SALARIED, reconciliation=note)
    assert any("3 difference" in w for w in summary.warnings)
    paid = next(b for b in summary.blocks if b.id == "taxes_paid")
    assert any(line.text and "2 rows match, 3 need attention" in line.text for line in paid.lines)


def test_the_assessment_year_line_exists_only_under_the_1961_act() -> None:
    old = _summary(SALARIED)
    assert _line(old, "assessment_year").text == "2026-27"
    filing = FILING["2025-26"]
    new = build_summary(SALARIED, BOOK.for_year("2026-27"), filing, _answers(filing))
    year_block = new.blocks[0]
    assert all(line.key != "assessment_year" for line in year_block.lines)
    assert _line(new, "law").text == "Income-tax Act, 2025"


def test_a_documents_checklist_follows_the_inputs() -> None:
    plain = _summary(TaxpayerInputs(salary_gross_paise=100 * PAISE_PER_RUPEE * 10_000))
    docs = [line.text or "" for line in plain.blocks[-1].lines]
    assert not any("Capital gains" in d for d in docs)
    gains = _summary(TaxpayerInputs(salary_gross_paise=150_000_000, ltcg_equity_paise=5_000_000))
    assert any("Capital gains" in (line.text or "") for line in gains.blocks[-1].lines)
