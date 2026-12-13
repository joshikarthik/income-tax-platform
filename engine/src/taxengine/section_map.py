"""Which section of each Act a concept lives in.

The engine names things by a stable concept key such as "80C". The Income-tax Act, 1961 and the
Income-tax Act, 2025 number the same idea differently. This file records both numbers, with the
official page they were read from, so a trace or a guide can name the right section for the year.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from taxengine.rules import RulesError


@dataclass(frozen=True, slots=True)
class SectionEntry:
    label: str
    ita1961: str
    ita2025: str
    link: str
    date_read: str


def _filled(value: Any, where: str) -> str:
    text = str(value).strip() if value is not None else ""
    if not text or text.upper().startswith("PASTE"):
        raise RulesError(f"{where}: is empty or still a placeholder")
    return text


def load_section_map(path: Path) -> dict[str, SectionEntry]:
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    concepts = raw.get("concepts") if isinstance(raw, dict) else None
    if not isinstance(concepts, dict) or not concepts:
        raise RulesError(f"{path.name}: expected a 'concepts' mapping with at least one entry")
    result: dict[str, SectionEntry] = {}
    for key, entry in concepts.items():
        where = f"concept {key}"
        if not isinstance(entry, dict):
            raise RulesError(f"{where}: expected a mapping")
        source = entry.get("source")
        if not isinstance(source, dict):
            raise RulesError(f"{where}: source is missing")
        link = str(source.get("link", ""))
        if not link.startswith("https://"):
            raise RulesError(f"{where}: source link must start with https://")
        result[str(key)] = SectionEntry(
            label=_filled(entry.get("label"), f"{where} label"),
            ita1961=_filled(entry.get("ita1961"), f"{where} ita1961"),
            ita2025=_filled(entry.get("ita2025"), f"{where} ita2025"),
            link=link,
            date_read=_filled(source.get("date_read"), f"{where} source date_read"),
        )
    return result
