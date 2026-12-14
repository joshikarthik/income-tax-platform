"""All rule sets, one per income year, and the choice of which one applies.

Rule files live in the rules folder and are named fyYYYY-YY.yaml (Income-tax Act, 1961) or
tyYYYY-YY.yaml (Income-tax Act, 2025). The year in the file name must match the year inside.
"""

import re
from dataclasses import dataclass
from pathlib import Path

from taxengine.rules import RulesError, RuleSet, load_rules

NOT_A_RULE_FILE = {"section-map.yaml", "filing-rules.yaml"}


class UnknownYearError(ValueError):
    """No rule set exists for the requested income year."""


@dataclass(frozen=True, slots=True)
class RuleBook:
    years: dict[str, RuleSet]

    def known_years(self) -> list[str]:
        return sorted(self.years)

    def for_year(self, income_year: str) -> RuleSet:
        try:
            return self.years[income_year]
        except KeyError:
            known = ", ".join(self.known_years()) or "none"
            raise UnknownYearError(
                f"no rules for income year {income_year}; rules exist for: {known}"
            ) from None


def income_year_of_assessment_year(assessment_year: str) -> str:
    """Under the 1961 Act the income of 2025-26 is assessed in assessment year 2026-27."""
    match = re.fullmatch(r"(\d{4})-(\d{2})", assessment_year)
    if match is None:
        raise ValueError(f"{assessment_year!r} is not an assessment year like 2026-27")
    start = int(match.group(1)) - 1
    return f"{start}-{(start + 1) % 100:02d}"


def load_rulebook(directory: Path) -> RuleBook:
    years: dict[str, RuleSet] = {}
    for path in sorted(directory.glob("*.yaml")):
        if path.name in NOT_A_RULE_FILE:
            continue
        rules = load_rules(path)
        if path.stem not in (f"fy{rules.income_year}", f"ty{rules.income_year}"):
            raise RulesError(
                f"{path.name}: the file name must be fy{rules.income_year}.yaml or "
                f"ty{rules.income_year}.yaml to match income_year {rules.income_year}"
            )
        if rules.income_year in years:
            raise RulesError(f"{path.name}: income year {rules.income_year} appears twice")
        years[rules.income_year] = rules
    return RuleBook(years=years)
