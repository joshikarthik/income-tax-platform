"""The guided filing flow for one return form: screen by screen, written from the official manual.

A flow file says, step by step, which portal screen to open, what to do, what you should see
afterwards (the check), and which of your summary figures goes into which box (by summary key).
The words come from the department's manual and are written by you; this code only checks the
shape and refuses placeholders.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from taxengine.filing_rules import FORM_ORDER
from taxengine.rules import RulesError
from taxengine.summary import is_known_key


@dataclass(frozen=True, slots=True)
class FlowField:
    portal_label: str
    key: str


@dataclass(frozen=True, slots=True)
class FlowStep:
    title: str
    screen: str
    instruction: str
    check: str
    fields: tuple[FlowField, ...]


@dataclass(frozen=True, slots=True)
class Flow:
    form: str
    manual_link: str
    manual_date_read: str
    steps: tuple[FlowStep, ...]


def _filled(value: object, where: str) -> str:
    text = str(value).strip() if value is not None else ""
    if not text or text.upper().startswith("PASTE"):
        raise RulesError(f"{where}: is empty or still a placeholder")
    return text


def load_flow_data(raw: Any) -> Flow:
    if not isinstance(raw, dict) or set(raw) != {"form", "manual", "steps"}:
        raise RulesError("flow: keys must be exactly form, manual and steps")
    form = str(raw["form"])
    if form not in FORM_ORDER:
        raise RulesError(f"flow: form must be one of {', '.join(FORM_ORDER)}")
    manual = raw["manual"]
    if not isinstance(manual, dict) or not str(manual.get("link", "")).startswith("https://"):
        raise RulesError("flow.manual: needs a link starting with https://")
    date_read = _filled(manual.get("date_read"), "flow.manual.date_read")
    steps_raw = raw["steps"]
    if not isinstance(steps_raw, list) or not steps_raw:
        raise RulesError("flow.steps: needs at least one step")
    steps: list[FlowStep] = []
    for number, item in enumerate(steps_raw, start=1):
        where = f"step {number}"
        if not isinstance(item, dict) or not {"title", "screen", "instruction", "check"} <= set(
            item
        ):
            raise RulesError(f"{where}: needs title, screen, instruction and check")
        if set(item) - {"title", "screen", "instruction", "check", "fields"}:
            raise RulesError(f"{where}: has keys that are not allowed")
        fields: list[FlowField] = []
        for index, field in enumerate(item.get("fields") or []):
            here = f"{where}.fields[{index}]"
            if not isinstance(field, dict) or set(field) != {"portal_label", "key"}:
                raise RulesError(f"{here}: needs exactly portal_label and key")
            key = _filled(field["key"], f"{here}.key")
            if not is_known_key(key):
                raise RulesError(f"{here}: key {key!r} is not a summary key")
            fields.append(FlowField(_filled(field["portal_label"], f"{here}.portal_label"), key))
        steps.append(
            FlowStep(
                title=_filled(item["title"], f"{where}.title"),
                screen=_filled(item["screen"], f"{where}.screen"),
                instruction=_filled(item["instruction"], f"{where}.instruction"),
                check=_filled(item["check"], f"{where}.check"),
                fields=tuple(fields),
            )
        )
    return Flow(form, str(manual["link"]), date_read, tuple(steps))


def load_flow(path: Path) -> Flow:
    import yaml  # only needed for files; the browser passes already-parsed data

    return load_flow_data(yaml.safe_load(path.read_text(encoding="utf-8")))
