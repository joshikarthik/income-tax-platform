"""Compare your own records of tax deducted with the department's statement.

Both sides are lists of rows: who paid you (TAN), under which section, how much they paid or
credited, and how much tax they deducted. Rows are added up per (TAN, section) and then compared.
All amounts are whole paise. Nothing is rounded.
"""

import csv
import io
import re
from dataclasses import dataclass
from enum import StrEnum

from taxengine.money import format_inr

COLUMNS = (
    "deductor_tan",
    "deductor_name",
    "section",
    "amount_paid_rupees",
    "tax_deducted_rupees",
)
_AMOUNT = re.compile(r"^\d+(\.\d{1,2})?$")


@dataclass(frozen=True, slots=True)
class CreditRow:
    tan: str  # the deductor's Tax Deduction Account Number
    deductor: str
    section: str
    paid_paise: int  # amount paid or credited to you
    tax_paise: int  # tax the deductor deducted


class FlagKind(StrEnum):
    MISSING_IN_RECORDS = "missing_in_records"
    MISSING_IN_STATEMENT = "missing_in_statement"
    AMOUNT_DIFFERS = "amount_differs"


@dataclass(frozen=True, slots=True)
class Tolerances:
    """How far apart two figures may be and still count as the same."""

    paid_paise: int = 100  # Rs 1 on the amount paid, to allow for rounding by the deductor
    tax_paise: int = 0  # tax deducted must match to the paisa


@dataclass(frozen=True, slots=True)
class Flag:
    kind: FlagKind
    tan: str
    deductor: str
    section: str
    mine_paid_paise: int
    mine_tax_paise: int
    statement_paid_paise: int
    statement_tax_paise: int
    tax_difference_paise: int  # my tax minus the statement's tax
    action: str


@dataclass(frozen=True, slots=True)
class Reconciliation:
    matched: int
    flags: tuple[Flag, ...]
    mine_tax_total_paise: int
    statement_tax_total_paise: int


def _amount(text: str, where: str) -> int:
    cleaned = text.replace(",", "").strip()
    if not _AMOUNT.match(cleaned):
        raise ValueError(f"{where}: {text!r} is not an amount (digits, at most 2 decimals)")
    rupees, _, fraction = cleaned.partition(".")
    return int(rupees) * 100 + int(fraction.ljust(2, "0") or "0")


def parse_rows(text: str) -> list[CreditRow]:
    """Read a CSV file's text. Raises ValueError that names the row that is wrong."""
    reader = csv.reader(io.StringIO(text))
    header = next(reader, None)
    if header is None or tuple(h.strip() for h in header) != COLUMNS:
        raise ValueError(f"the first line must have exactly these columns: {', '.join(COLUMNS)}")
    rows: list[CreditRow] = []
    for number, cells in enumerate(reader, start=2):
        if not any(cell.strip() for cell in cells):
            continue  # blank line
        if len(cells) != len(COLUMNS):
            raise ValueError(f"row {number}: expected {len(COLUMNS)} columns, found {len(cells)}")
        tan, name, section, paid, tax = (cell.strip() for cell in cells)
        if not tan:
            raise ValueError(f"row {number}: the tan is empty")
        if not section:
            raise ValueError(f"row {number}: the section is empty")
        rows.append(
            CreditRow(
                tan=tan.upper(),
                deductor=name,
                section=section.upper(),
                paid_paise=_amount(paid, f"row {number}, amount_paid_rupees"),
                tax_paise=_amount(tax, f"row {number}, tax_deducted_rupees"),
            )
        )
    return rows


@dataclass(slots=True)
class _Total:
    deductor: str = ""
    paid: int = 0
    tax: int = 0


def _add_up(rows: list[CreditRow]) -> dict[tuple[str, str], _Total]:
    totals: dict[tuple[str, str], _Total] = {}
    for item in rows:
        total = totals.setdefault((item.tan, item.section), _Total())
        total.deductor = total.deductor or item.deductor
        total.paid += item.paid_paise
        total.tax += item.tax_paise
    return totals


def _action(kind: FlagKind, deductor: str, difference: int) -> str:
    who = deductor or "this deductor"
    if kind is FlagKind.MISSING_IN_RECORDS:
        return (
            f"The statement shows tax deducted by {who} that you have not recorded. Find the "
            "certificate (Form 16 or Form 16A) from them and add it to your records."
        )
    if kind is FlagKind.MISSING_IN_STATEMENT:
        return (
            f"You recorded tax deducted by {who}, but it is not in the statement. Check the TAN "
            "and section on your certificate. If they are right, ask the deductor to correct "
            "their TDS return. Until it appears, the department may not give you credit for it."
        )
    return (
        f"Your record and the statement disagree by {format_inr(abs(difference))} of tax for "
        f"{who}. Compare with your certificate. If the certificate matches your record, ask the "
        "deductor to correct their return. If it matches the statement, fix your record."
    )


def reconcile(
    mine: list[CreditRow],
    statement: list[CreditRow],
    tolerances: Tolerances | None = None,
) -> Reconciliation:
    limits = tolerances or Tolerances()
    mine_totals = _add_up(mine)
    statement_totals = _add_up(statement)
    flags: list[Flag] = []
    matched = 0
    for key in sorted(mine_totals.keys() | statement_totals.keys()):
        m = mine_totals.get(key)
        s = statement_totals.get(key)
        tan, section = key
        if m is not None and s is not None:
            same = (
                abs(m.paid - s.paid) <= limits.paid_paise and abs(m.tax - s.tax) <= limits.tax_paise
            )
            if same:
                matched += 1
                continue
            kind = FlagKind.AMOUNT_DIFFERS
        elif s is not None:
            kind = FlagKind.MISSING_IN_RECORDS
        else:
            kind = FlagKind.MISSING_IN_STATEMENT
        mine_paid, mine_tax = (m.paid, m.tax) if m else (0, 0)
        stmt_paid, stmt_tax = (s.paid, s.tax) if s else (0, 0)
        name = (m.deductor if m else "") or (s.deductor if s else "")
        difference = mine_tax - stmt_tax
        flags.append(
            Flag(
                kind=kind,
                tan=tan,
                deductor=name,
                section=section,
                mine_paid_paise=mine_paid,
                mine_tax_paise=mine_tax,
                statement_paid_paise=stmt_paid,
                statement_tax_paise=stmt_tax,
                tax_difference_paise=difference,
                action=_action(kind, name, difference),
            )
        )
    return Reconciliation(
        matched=matched,
        flags=tuple(flags),
        mine_tax_total_paise=sum(t.tax for t in mine_totals.values()),
        statement_tax_total_paise=sum(t.tax for t in statement_totals.values()),
    )
