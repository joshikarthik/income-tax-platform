"""Load and validate a rule set from a YAML file.

The engine never hard-codes a tax figure. Every figure comes from a rules file,
and this loader refuses a file that is incomplete or looks wrong.
"""

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any


class RulesError(ValueError):
    """The rules file is missing something or contains something invalid."""


@dataclass(frozen=True, slots=True)
class Slab:
    upto_paise: int | None  # None means "no upper limit"
    rate_percent: int


@dataclass(frozen=True, slots=True)
class Rebate:
    max_paise: int
    income_limit_paise: int
    marginal_relief: bool
    applies_to_special_rate_tax: bool


@dataclass(frozen=True, slots=True)
class CapitalGainsRules:
    stcg_equity_rate_basis_points: int
    ltcg_equity_rate_basis_points: int
    ltcg_equity_exemption_paise: int


@dataclass(frozen=True, slots=True)
class RegimeRules:
    standard_deduction_paise: int
    slabs: tuple[Slab, ...]
    rebate: Rebate
    deduction_caps_paise: dict[str, int]
    employer_nps_percent_of_basic: int


@dataclass(frozen=True, slots=True)
class RuleSet:
    income_year: str
    law: str
    assessment_year: str | None
    cess_percent: int
    max_supported_taxable_income_paise: int
    capital_gains: CapitalGainsRules
    regimes: dict[str, RegimeRules]

    def known_sections(self) -> set[str]:
        # 80CCD2 (employer NPS) is a percentage of basic salary, not a fixed cap.
        sections: set[str] = {"80CCD2"}
        for regime in self.regimes.values():
            sections.update(regime.deduction_caps_paise)
        return sections


def _mapping(
    value: Any, where: str, keys: set[str], optional: frozenset[str] = frozenset()
) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise RulesError(f"{where}: expected a mapping")
    missing = keys - set(value)
    extra = set(value) - keys - optional
    if missing:
        raise RulesError(f"{where}: missing {sorted(missing)}")
    if extra:
        raise RulesError(f"{where}: unexpected {sorted(extra)}")
    return value


def _paise(value: Any, where: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise RulesError(f"{where}: expected whole paise (a non-negative integer)")
    return value


def _percent(value: Any, where: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 100:
        raise RulesError(f"{where}: expected a whole percentage from 0 to 100")
    return value


def _basis_points(value: Any, where: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 10_000:
        raise RulesError(f"{where}: expected whole basis points from 0 to 10000")
    return value


def _slabs(value: Any, where: str) -> tuple[Slab, ...]:
    if not isinstance(value, list) or not value:
        raise RulesError(f"{where}: expected a non-empty list of slabs")
    slabs: list[Slab] = []
    previous = 0
    for index, item in enumerate(value):
        here = f"{where}[{index}]"
        row = _mapping(item, here, {"upto_paise", "rate_percent"})
        rate = _percent(row["rate_percent"], f"{here}.rate_percent")
        is_last = index == len(value) - 1
        if row["upto_paise"] is None:
            if not is_last:
                raise RulesError(f"{here}: only the last slab may have no upper limit")
            slabs.append(Slab(None, rate))
            continue
        upto = _paise(row["upto_paise"], f"{here}.upto_paise")
        if upto <= previous:
            raise RulesError(f"{here}: slab limits must increase")
        if is_last:
            raise RulesError(f"{here}: the last slab must have upto_paise: null")
        slabs.append(Slab(upto, rate))
        previous = upto
    return tuple(slabs)


def _regime(value: Any, where: str) -> RegimeRules:
    data = _mapping(
        value,
        where,
        {
            "standard_deduction_paise",
            "slabs",
            "rebate",
            "deduction_caps_paise",
            "employer_nps_percent_of_basic",
        },
    )
    rebate = _mapping(
        data["rebate"],
        f"{where}.rebate",
        {"max_paise", "income_limit_paise", "marginal_relief", "applies_to_special_rate_tax"},
    )
    for flag in ("marginal_relief", "applies_to_special_rate_tax"):
        if not isinstance(rebate[flag], bool):
            raise RulesError(f"{where}.rebate.{flag}: expected true or false")
    caps_raw = data["deduction_caps_paise"]
    if not isinstance(caps_raw, dict):
        raise RulesError(f"{where}.deduction_caps_paise: expected a mapping")
    caps = {
        str(section): _paise(cap, f"{where}.deduction_caps_paise.{section}")
        for section, cap in caps_raw.items()
    }
    return RegimeRules(
        standard_deduction_paise=_paise(
            data["standard_deduction_paise"], f"{where}.standard_deduction_paise"
        ),
        slabs=_slabs(data["slabs"], f"{where}.slabs"),
        rebate=Rebate(
            max_paise=_paise(rebate["max_paise"], f"{where}.rebate.max_paise"),
            income_limit_paise=_paise(
                rebate["income_limit_paise"], f"{where}.rebate.income_limit_paise"
            ),
            marginal_relief=rebate["marginal_relief"],
            applies_to_special_rate_tax=rebate["applies_to_special_rate_tax"],
        ),
        deduction_caps_paise=caps,
        employer_nps_percent_of_basic=_percent(
            data["employer_nps_percent_of_basic"], f"{where}.employer_nps_percent_of_basic"
        ),
    )


def _capital_gains(value: Any) -> CapitalGainsRules:
    data = _mapping(
        value,
        "capital_gains",
        {
            "stcg_equity_rate_basis_points",
            "ltcg_equity_rate_basis_points",
            "ltcg_equity_exemption_paise",
        },
    )
    return CapitalGainsRules(
        stcg_equity_rate_basis_points=_basis_points(
            data["stcg_equity_rate_basis_points"], "capital_gains.stcg_equity_rate_basis_points"
        ),
        ltcg_equity_rate_basis_points=_basis_points(
            data["ltcg_equity_rate_basis_points"], "capital_gains.ltcg_equity_rate_basis_points"
        ),
        ltcg_equity_exemption_paise=_paise(
            data["ltcg_equity_exemption_paise"], "capital_gains.ltcg_equity_exemption_paise"
        ),
    )


def _text(value: Any, where: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise RulesError(f"{where}: must be non-empty text")
    return value


def _income_year(value: Any) -> str:
    match = re.fullmatch(r"(\d{4})-(\d{2})", value) if isinstance(value, str) else None
    if match is None or (int(match.group(1)) + 1) % 100 != int(match.group(2)):
        raise RulesError(f"income_year: {value!r} must be two consecutive years like 2025-26")
    return str(value)


def _check_sources(value: Any) -> None:
    if not isinstance(value, list) or not value:
        raise RulesError("sources: every rules file needs at least one source")
    for index, item in enumerate(value):
        row = _mapping(item, f"sources[{index}]", {"figure", "link", "date_read"})
        if not str(row["link"]).startswith("https://"):
            raise RulesError(f"sources[{index}].link: must be a full https:// link")
        if not str(row["date_read"]).strip():
            raise RulesError(f"sources[{index}].date_read: must not be empty")


def load_rules(path: Path) -> RuleSet:
    return load_rules_text(path.read_text(encoding="utf-8"))


def load_rules_text(text: str) -> RuleSet:
    """Read rules written as YAML text."""
    # Imported here, not at the top, so code that only has JSON (the browser) needs no YAML library.
    import yaml

    return load_rules_data(yaml.safe_load(text))


def load_rules_data(raw: Any) -> RuleSet:
    """Validate rules already turned into plain Python data (dicts, lists, numbers, text)."""
    data = _mapping(
        raw,
        "rules file",
        {
            "income_year",
            "law",
            "cess_percent",
            "max_supported_taxable_income_paise",
            "capital_gains",
            "regimes",
            "sources",
        },
        optional=frozenset({"assessment_year"}),  # the 2025 Act has no assessment year
    )
    _check_sources(data["sources"])
    regimes_raw = _mapping(data["regimes"], "regimes", {"new", "old"})
    return RuleSet(
        income_year=_income_year(data.get("income_year")),
        law=_text(data.get("law"), "law"),
        assessment_year=(
            None if data.get("assessment_year") is None else str(data["assessment_year"])
        ),
        cess_percent=_percent(data["cess_percent"], "cess_percent"),
        max_supported_taxable_income_paise=_paise(
            data["max_supported_taxable_income_paise"], "max_supported_taxable_income_paise"
        ),
        capital_gains=_capital_gains(data["capital_gains"]),
        regimes={
            "new": _regime(regimes_raw["new"], "regimes.new"),
            "old": _regime(regimes_raw["old"], "regimes.old"),
        },
    )
