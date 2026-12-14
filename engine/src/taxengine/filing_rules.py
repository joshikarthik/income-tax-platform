"""Which income-tax return form a taxpayer may use, and how figures are rounded for filing.

The limits live in rules/filing-rules.yaml, one block per income year, each with a source link
and the date it was read. Nothing about the forms is written in this code.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from taxengine.rules import RulesError

FORM_ORDER = ("ITR-1", "ITR-2")


@dataclass(frozen=True, slots=True)
class Disqualifier:
    key: str
    question: str  # answering "yes" means this form cannot be used


@dataclass(frozen=True, slots=True)
class FormRules:
    name: str
    max_total_income_paise: int | None  # None means no limit
    max_ltcg_equity_paise: int | None
    allows_stcg_equity: bool
    disqualifiers: tuple[Disqualifier, ...]


@dataclass(frozen=True, slots=True)
class Rounding:
    income_step_paise: int
    tax_step_paise: int


@dataclass(frozen=True, slots=True)
class FilingRules:
    income_year: str
    forms: dict[str, FormRules]
    rounding: Rounding


def _text(value: Any, where: str) -> str:
    text = str(value).strip() if value is not None else ""
    if not text or text.upper().startswith("PASTE"):
        raise RulesError(f"{where}: is empty or still a placeholder")
    return text


def _paise_or_none(value: Any, where: str) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise RulesError(f"{where}: must be whole paise, zero or more (or null for no limit)")
    return value


def _step(value: Any, where: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise RulesError(f"{where}: must be a whole number of paise above zero")
    return value


def _check_sources(value: Any, where: str) -> None:
    if not isinstance(value, list) or not value:
        raise RulesError(f"{where}: needs at least one source")
    for index, item in enumerate(value):
        if not isinstance(item, dict) or not str(item.get("link", "")).startswith("https://"):
            raise RulesError(f"{where}.sources[{index}]: needs a link starting with https://")
        _text(item.get("date_read"), f"{where}.sources[{index}].date_read")
        _text(item.get("figure"), f"{where}.sources[{index}].figure")


def _form(name: str, raw: Any, where: str) -> FormRules:
    if not isinstance(raw, dict):
        raise RulesError(f"{where}: expected a mapping")
    expected = {
        "max_total_income_paise",
        "max_ltcg_equity_paise",
        "allows_stcg_equity",
        "disqualifiers",
    }
    if set(raw) != expected:
        raise RulesError(f"{where}: keys must be exactly {sorted(expected)}")
    if not isinstance(raw["allows_stcg_equity"], bool):
        raise RulesError(f"{where}.allows_stcg_equity: must be true or false")
    disqualifiers = []
    seen: set[str] = set()
    for index, item in enumerate(raw["disqualifiers"] or []):
        here = f"{where}.disqualifiers[{index}]"
        if not isinstance(item, dict) or set(item) != {"key", "question"}:
            raise RulesError(f"{here}: needs exactly key and question")
        key = _text(item["key"], f"{here}.key")
        if key in seen:
            raise RulesError(f"{here}: key {key} appears twice")
        seen.add(key)
        disqualifiers.append(Disqualifier(key, _text(item["question"], f"{here}.question")))
    return FormRules(
        name=name,
        max_total_income_paise=_paise_or_none(
            raw["max_total_income_paise"], f"{where}.max_total_income_paise"
        ),
        max_ltcg_equity_paise=_paise_or_none(
            raw["max_ltcg_equity_paise"], f"{where}.max_ltcg_equity_paise"
        ),
        allows_stcg_equity=raw["allows_stcg_equity"],
        disqualifiers=tuple(disqualifiers),
    )


def load_filing_data(raw: Any) -> dict[str, FilingRules]:
    """Validate filing rules already turned into plain data. Keys of the result are income years."""
    years = raw.get("years") if isinstance(raw, dict) else None
    if not isinstance(years, dict) or not years:
        raise RulesError("filing rules: expected a 'years' mapping with at least one year")
    result: dict[str, FilingRules] = {}
    for year, block in years.items():
        where = f"year {year}"
        if not isinstance(block, dict) or set(block) != {"sources", "rounding", "forms"}:
            raise RulesError(f"{where}: keys must be exactly sources, rounding and forms")
        _check_sources(block["sources"], where)
        rounding = block["rounding"]
        if not isinstance(rounding, dict) or set(rounding) != {
            "income_step_paise",
            "tax_step_paise",
        }:
            raise RulesError(f"{where}.rounding: needs income_step_paise and tax_step_paise")
        forms_raw = block["forms"]
        if not isinstance(forms_raw, dict) or set(forms_raw) != set(FORM_ORDER):
            raise RulesError(f"{where}.forms: must have exactly {', '.join(FORM_ORDER)}")
        result[str(year)] = FilingRules(
            income_year=str(year),
            forms={n: _form(n, forms_raw[n], f"{where}.{n}") for n in FORM_ORDER},
            rounding=Rounding(
                _step(rounding["income_step_paise"], f"{where}.rounding.income_step_paise"),
                _step(rounding["tax_step_paise"], f"{where}.rounding.tax_step_paise"),
            ),
        )
    return result


def load_filing_rules(path: Path) -> dict[str, FilingRules]:
    import yaml  # only needed for files; the browser passes already-parsed data

    return load_filing_data(yaml.safe_load(path.read_text(encoding="utf-8")))
