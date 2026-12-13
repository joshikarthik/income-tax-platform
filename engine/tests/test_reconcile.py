from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

from taxengine.reconcile import (
    CreditRow,
    FlagKind,
    Tolerances,
    parse_rows,
    reconcile,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURES = REPO_ROOT / "data" / "synthetic" / "reconciliation"
HEADER = "deductor_tan,deductor_name,section,amount_paid_rupees,tax_deducted_rupees\n"


def row(
    tan: str = "ZZZZ00001A", section: str = "192", paid: int = 100_000, tax: int = 10_000
) -> CreditRow:
    return CreditRow(tan=tan, deductor="Example", section=section, paid_paise=paid, tax_paise=tax)


# ---------- reading the files ----------


def test_parse_rows_reads_exact_paise() -> None:
    rows = parse_rows(HEADER + 'ZZZZ00001A,Example Ltd,192,"15,00,000.50",125000\n')
    assert rows == [
        CreditRow("ZZZZ00001A", "Example Ltd", "192", paid_paise=150_000_050, tax_paise=12_500_000)
    ]


def test_parse_rows_tidies_the_tan_and_section() -> None:
    (parsed,) = parse_rows(HEADER + " zzzz00001a ,Example,194a,10,1\n")
    assert parsed.tan == "ZZZZ00001A"
    assert parsed.section == "194A"


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ("ZZZZ00001A,Example,192,abc,10\n", "row 2"),
        ("ZZZZ00001A,Example,192,10,-5\n", "row 2"),
        ("ZZZZ00001A,Example,192,10,1.234\n", "row 2"),
        (",Example,192,10,1\n", "tan"),
        ("ZZZZ00001A,Example,,10,1\n", "section"),
        ("ZZZZ00001A,Example,192,10\n", "row 2"),
    ],
)
def test_parse_rows_names_the_row_that_is_wrong(body: str, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        parse_rows(HEADER + body)


def test_parse_rows_needs_the_right_header() -> None:
    with pytest.raises(ValueError, match="columns"):
        parse_rows("tan,amount\nZZZZ00001A,10\n")


def test_parse_rows_accepts_an_empty_file_with_a_header() -> None:
    assert parse_rows(HEADER) == []


# ---------- matching ----------


def test_identical_lists_have_no_flags() -> None:
    result = reconcile([row()], [row()])
    assert result.flags == ()
    assert result.matched == 1


def test_a_row_only_in_the_statement_is_missing_in_records() -> None:
    result = reconcile([], [row(paid=5_000_000, tax=500_000)])
    (flag,) = result.flags
    assert flag.kind is FlagKind.MISSING_IN_RECORDS
    assert flag.tax_difference_paise == -500_000  # mine (0) minus statement
    assert "certificate" in flag.action.lower()


def test_a_row_only_in_my_records_is_missing_in_statement() -> None:
    result = reconcile([row(tax=7_000)], [])
    (flag,) = result.flags
    assert flag.kind is FlagKind.MISSING_IN_STATEMENT
    assert flag.tax_difference_paise == 7_000


def test_different_tax_is_flagged_with_the_difference() -> None:
    result = reconcile([row(tax=10_000)], [row(tax=10_001)])
    (flag,) = result.flags
    assert flag.kind is FlagKind.AMOUNT_DIFFERS
    assert flag.tax_difference_paise == -1


def test_small_differences_in_the_amount_paid_are_tolerated_but_not_in_tax() -> None:
    tolerance = Tolerances(paid_paise=100, tax_paise=0)
    assert reconcile([row(paid=100_000)], [row(paid=100_100)], tolerance).flags == ()
    assert len(reconcile([row(paid=100_000)], [row(paid=100_101)], tolerance).flags) == 1
    assert len(reconcile([row(tax=1)], [row(tax=2)], tolerance).flags) == 1


def test_quarterly_rows_for_one_deductor_are_added_up_before_comparing() -> None:
    mine = [row(paid=300, tax=30)]
    statement = [row(paid=100, tax=10), row(paid=100, tax=10), row(paid=100, tax=10)]
    assert reconcile(mine, statement).flags == ()


def test_the_same_deductor_under_two_sections_is_two_matches() -> None:
    mine = [row(section="192"), row(section="194A")]
    statement = [row(section="192")]
    result = reconcile(mine, statement)
    assert [f.section for f in result.flags] == ["194A"]


def test_totals_are_reported() -> None:
    result = reconcile([row(tax=10)], [row(tax=10), row(tan="ZZZZ00009Z", tax=5)])
    assert result.mine_tax_total_paise == 10
    assert result.statement_tax_total_paise == 15


def test_flags_come_out_in_a_stable_order() -> None:
    mine = [row(tan="ZZZZ00003C"), row(tan="ZZZZ00001A")]
    result = reconcile(mine, [])
    assert [f.tan for f in result.flags] == ["ZZZZ00001A", "ZZZZ00003C"]


# ---------- the synthetic fixture files ----------


def test_clean_fixture_pair_matches_even_though_a_bank_name_differs() -> None:
    mine = parse_rows((FIXTURES / "records-clean.csv").read_text(encoding="utf-8"))
    statement = parse_rows((FIXTURES / "statement-clean.csv").read_text(encoding="utf-8"))
    result = reconcile(mine, statement)
    assert result.flags == ()
    assert result.matched == 3


def test_problem_fixture_produces_one_flag_of_each_kind() -> None:
    mine = parse_rows((FIXTURES / "records-with-problems.csv").read_text(encoding="utf-8"))
    statement = parse_rows((FIXTURES / "statement-clean.csv").read_text(encoding="utf-8"))
    result = reconcile(mine, statement)
    by_tan = {f.tan: f.kind for f in result.flags}
    assert by_tan == {
        "ZZZZ00001A": FlagKind.AMOUNT_DIFFERS,
        "ZZZZ00003C": FlagKind.MISSING_IN_RECORDS,
        "ZZZZ00004D": FlagKind.MISSING_IN_STATEMENT,
    }
    assert result.matched == 1  # only the bank row matches exactly


# ---------- properties ----------

rows_strategy = st.lists(
    st.builds(
        CreditRow,
        tan=st.sampled_from(["ZZZZ00001A", "ZZZZ00002B", "ZZZZ00003C"]),
        deductor=st.just("Example"),
        section=st.sampled_from(["192", "194A"]),
        paid_paise=st.integers(0, 10_000_000),
        tax_paise=st.integers(0, 1_000_000),
    ),
    max_size=8,
)


@given(rows_strategy)
def test_a_list_always_matches_itself(rows: list[CreditRow]) -> None:
    assert reconcile(rows, rows).flags == ()


@given(rows_strategy, rows_strategy)
def test_swapping_sides_swaps_the_missing_kinds_and_flips_the_sign(
    mine: list[CreditRow], statement: list[CreditRow]
) -> None:
    forward = reconcile(mine, statement)
    backward = reconcile(statement, mine)
    assert len(forward.flags) == len(backward.flags)
    swap = {
        FlagKind.MISSING_IN_RECORDS: FlagKind.MISSING_IN_STATEMENT,
        FlagKind.MISSING_IN_STATEMENT: FlagKind.MISSING_IN_RECORDS,
        FlagKind.AMOUNT_DIFFERS: FlagKind.AMOUNT_DIFFERS,
    }
    for f, b in zip(forward.flags, backward.flags, strict=True):
        assert (f.tan, f.section) == (b.tan, b.section)
        assert swap[f.kind] is b.kind
        assert f.tax_difference_paise == -b.tax_difference_paise
