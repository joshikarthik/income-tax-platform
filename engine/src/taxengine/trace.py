"""The explanation trace: one step per figure, with the rule that produced it."""

from dataclasses import dataclass

from taxengine.money import format_inr


@dataclass(frozen=True, slots=True)
class TraceStep:
    step: str  # short name, e.g. "Standard deduction"
    rule: str  # where the rule comes from, e.g. "regimes.new.standard_deduction_paise"
    detail: str  # plain-words explanation of what was done
    amount_paise: int  # the figure this step produced


def format_trace(steps: tuple[TraceStep, ...]) -> str:
    lines = []
    for number, item in enumerate(steps, start=1):
        lines.append(f"{number:>2}. {item.step}: {format_inr(item.amount_paise)}")
        lines.append(f"      {item.detail}")
        lines.append(f"      rule: {item.rule}")
    return "\n".join(lines)
