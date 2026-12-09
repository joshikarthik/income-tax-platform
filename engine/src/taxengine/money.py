"""Money helpers.

Every amount in the engine is a whole number of paise stored in an int.
Rs 1 = 100 paise. We never use floats for money.
"""

from decimal import Decimal, InvalidOperation

PAISE_PER_RUPEE = 100


def rupees_to_paise(text: str) -> int:
    """Convert text such as '15,00,000' or '12,34,567.89' to whole paise."""
    cleaned = text.replace(",", "").replace("Rs", "").replace("₹", "").strip()
    try:
        value = Decimal(cleaned)
    except InvalidOperation as exc:
        raise ValueError(f"not a money amount: {text!r}") from exc
    paise = value * PAISE_PER_RUPEE
    if paise != paise.to_integral_value():
        raise ValueError(f"more than two decimal places: {text!r}")
    return int(paise)


def format_inr(paise: int) -> str:
    """Format paise as rupees with Indian digit grouping, e.g. 'Rs 12,34,567.89'."""
    sign = "-" if paise < 0 else ""
    rupees, remainder = divmod(abs(paise), PAISE_PER_RUPEE)
    digits = str(rupees)
    if len(digits) > 3:
        head, tail = digits[:-3], digits[-3:]
        groups: list[str] = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        digits = ",".join([*groups, tail])
    return f"{sign}Rs {digits}.{remainder:02d}"


def percent_of(paise: int, percent: int) -> int:
    """Return paise * percent / 100, rounded half up, using whole numbers only."""
    if paise < 0:
        raise ValueError("amount must not be negative")
    return (paise * percent * 2 + 100) // 200


def basis_points_of(paise: int, basis_points: int) -> int:
    """Return paise * basis_points / 10,000, rounded half up. 100 basis points = 1%."""
    if paise < 0:
        raise ValueError("amount must not be negative")
    return (paise * basis_points * 2 + 10_000) // 20_000


def round_to_nearest(paise: int, step_paise: int) -> int:
    """Round to the nearest multiple of step_paise, halves rounding up."""
    if paise < 0 or step_paise <= 0:
        raise ValueError("amount must not be negative and step must be positive")
    return ((paise + step_paise // 2) // step_paise) * step_paise
