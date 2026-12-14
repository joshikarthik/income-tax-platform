"""The guided filing document: a step-by-step walkthrough of the official portal, with your numbers.

Nothing is filed by this tool. The guide tells you what to type where; you do the filing and the
e-verification yourself on the department's portal.
"""

from dataclasses import dataclass

from taxengine.flow import Flow
from taxengine.money import format_inr
from taxengine.summary import Line, Summary

NOTICES = (
    "This is not tax advice. It is a learning tool: check every figure against the official "
    "sources.",
    "You file, not this app. Nothing here is sent to the department. You enter the figures on the "
    "official portal and complete the e-verification yourself.",
)
NOT_APPLICABLE = "Not applicable to you (nothing to enter)"


@dataclass(frozen=True, slots=True)
class GuideField:
    portal_label: str
    value: str


@dataclass(frozen=True, slots=True)
class GuideStep:
    number: int
    title: str
    screen: str
    instruction: str
    check: str
    fields: tuple[GuideField, ...]


@dataclass(frozen=True, slots=True)
class Guide:
    form: str
    income_year: str
    notices: tuple[str, ...]
    manual_link: str
    manual_date_read: str
    steps: tuple[GuideStep, ...]


def _lines_by_key(summary: Summary) -> dict[str, Line]:
    return {line.key: line for block in summary.blocks for line in block.lines if line.key}


def _value(line: Line | None) -> str:
    if line is None:
        return NOT_APPLICABLE
    if line.paise is not None:
        return format_inr(line.paise)
    return line.text or NOT_APPLICABLE


def build_guide(summary: Summary, flows: dict[str, Flow]) -> Guide | None:
    """The guide for the form the summary chose, or None if no form or no flow exists."""
    if summary.form is None or summary.form not in flows:
        return None
    flow = flows[summary.form]
    lines = _lines_by_key(summary)
    steps = tuple(
        GuideStep(
            number=number,
            title=step.title,
            screen=step.screen,
            instruction=step.instruction,
            check=step.check,
            fields=tuple(GuideField(f.portal_label, _value(lines.get(f.key))) for f in step.fields),
        )
        for number, step in enumerate(flow.steps, start=1)
    )
    return Guide(
        form=flow.form,
        income_year=summary.income_year,
        notices=NOTICES,
        manual_link=flow.manual_link,
        manual_date_read=flow.manual_date_read,
        steps=steps,
    )
