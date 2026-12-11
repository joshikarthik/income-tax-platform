import json
from pathlib import Path

import yaml

from taxengine.export_rules import export_rules
from taxengine.rules import load_rules, load_rules_data, load_rules_text
from taxengine.webapi import calculate_json

REPO_ROOT = Path(__file__).resolve().parents[2]
RULES_FILE = REPO_ROOT / "rules" / "fy2025-26.yaml"
# The browser gets the rules as JSON (no YAML library needed there).
RULES_TEXT = json.dumps(yaml.safe_load(RULES_FILE.read_text(encoding="utf-8")))


def test_all_loaders_agree() -> None:
    from_file = load_rules(RULES_FILE)
    assert load_rules_text(RULES_FILE.read_text(encoding="utf-8")) == from_file
    assert load_rules_data(json.loads(RULES_TEXT)) == from_file


def test_export_rules_writes_validated_json(tmp_path: Path) -> None:
    target = tmp_path / "rules.json"
    export_rules(RULES_FILE, target)
    assert load_rules_data(json.loads(target.read_text(encoding="utf-8"))) == load_rules(RULES_FILE)


def test_export_rules_refuses_a_broken_rules_file(tmp_path: Path) -> None:
    broken = tmp_path / "broken.yaml"
    broken.write_text("assessment_year: 2026-27\n", encoding="utf-8")
    target = tmp_path / "rules.json"
    try:
        export_rules(broken, target)
    except ValueError:
        pass
    else:
        raise AssertionError("a broken rules file must not be exported")
    assert not target.exists()


def test_calculate_json_returns_both_regimes_and_a_trace() -> None:
    request = json.dumps({"salary_gross_paise": 150_000_000})
    reply = json.loads(calculate_json(request, RULES_TEXT))
    assert reply["ok"] is True
    assert reply["cheaper"] in {"new", "old", "same"}
    assert reply["new"]["total_tax_paise"] > 0
    assert reply["new"]["trace"][0]["step"]
    assert set(reply["new"]["trace"][0]) == {"step", "rule", "detail", "amount_paise"}


def test_calculate_json_reports_problems_instead_of_raising() -> None:
    reply = json.loads(calculate_json("{not json", RULES_TEXT))
    assert reply == {"ok": False, "error": reply["error"]}
    assert "valid" in reply["error"].lower()


def test_calculate_json_rejects_fractional_or_unknown_fields() -> None:
    bad_money = json.loads(calculate_json('{"salary_gross_paise": 10.5}', RULES_TEXT))
    unknown = json.loads(calculate_json('{"salary": 1}', RULES_TEXT))
    assert bad_money["ok"] is False
    assert unknown["ok"] is False


def test_calculate_json_passes_engine_refusals_on_as_messages() -> None:
    too_big = json.loads(calculate_json('{"salary_gross_paise": 99999999999}', RULES_TEXT))
    assert too_big["ok"] is False
    assert too_big["error"]
