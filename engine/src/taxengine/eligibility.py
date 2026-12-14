"""Decide which return form (ITR-1 or ITR-2) the facts allow, and say why not, in plain words."""

from collections.abc import Mapping
from dataclasses import dataclass

from taxengine.filing_rules import FORM_ORDER, FilingRules, FormRules
from taxengine.money import format_inr


@dataclass(frozen=True, slots=True)
class FormFacts:
    total_income_paise: int
    ltcg_equity_paise: int
    stcg_equity_paise: int


@dataclass(frozen=True, slots=True)
class FormCheck:
    form: str
    eligible: bool
    reasons: tuple[str, ...]  # empty when eligible


@dataclass(frozen=True, slots=True)
class FormChoice:
    chosen: str | None  # None when neither form can be used
    checks: tuple[FormCheck, ...]


def check_form(rules: FormRules, facts: FormFacts, answers: Mapping[str, bool]) -> FormCheck:
    reasons: list[str] = []
    limit = rules.max_total_income_paise
    if limit is not None and facts.total_income_paise > limit:
        reasons.append(
            f"Total income {format_inr(facts.total_income_paise)} is above the limit of "
            f"{format_inr(limit)}."
        )
    ltcg_limit = rules.max_ltcg_equity_paise
    if ltcg_limit is not None and facts.ltcg_equity_paise > ltcg_limit:
        reasons.append(
            f"Long-term gains on listed equity {format_inr(facts.ltcg_equity_paise)} are above "
            f"the limit of {format_inr(ltcg_limit)}."
        )
    if facts.stcg_equity_paise > 0 and not rules.allows_stcg_equity:
        reasons.append("Short-term gains on listed equity cannot be reported on this form.")
    for item in rules.disqualifiers:
        if item.key not in answers:
            reasons.append(f"Not answered yet: {item.question}")
        elif answers[item.key]:
            reasons.append(f"You answered yes to: {item.question}")
    return FormCheck(rules.name, not reasons, tuple(reasons))


def choose_form(rules: FilingRules, facts: FormFacts, answers: Mapping[str, bool]) -> FormChoice:
    """The first form, in the order ITR-1 then ITR-2, that the facts allow."""
    checks = tuple(check_form(rules.forms[name], facts, answers) for name in FORM_ORDER)
    chosen = next((check.form for check in checks if check.eligible), None)
    return FormChoice(chosen, checks)
