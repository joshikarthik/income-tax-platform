import json
from pathlib import Path

import yaml

from taxengine.export_rules import export_filing, export_rulebook, export_rules
from taxengine.rules import load_rules, load_rules_data, load_rules_text
from taxengine.webapi import calculate_json, reconcile_json, summary_json

REPO_ROOT = Path(__file__).resolve().parents[2]
RULES_FILE = REPO_ROOT / "rules" / "fy2025-26.yaml"
RECON = REPO_ROOT / "data" / "synthetic" / "reconciliation"
# The browser gets the rules as JSON (no YAML library needed there).
RULES_TEXT = json.dumps(yaml.safe_load(RULES_FILE.read_text(encoding="utf-8")))
FILING_RULES = REPO_ROOT / "rules" / "filing-rules.yaml"
FLOW_DIR = REPO_ROOT / "docs" / "filing-flow"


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


def test_reconcile_json_returns_flags_with_actions() -> None:
    mine = (RECON / "records-with-problems.csv").read_text(encoding="utf-8")
    statement = (RECON / "statement-clean.csv").read_text(encoding="utf-8")
    reply = json.loads(reconcile_json(mine, statement))
    assert reply["ok"] is True
    assert reply["matched"] == 1
    assert {f["kind"] for f in reply["flags"]} == {
        "amount_differs",
        "missing_in_records",
        "missing_in_statement",
    }
    assert all(f["action"] for f in reply["flags"])
    assert reply["statement_tax_total_paise"] == 12_500_000 + 240_000 + 180_000
    assert reply["mine_tax_total_paise"] == 12_000_000 + 240_000 + 250_000


def test_reconcile_json_reports_a_bad_file_with_the_side_that_is_wrong() -> None:
    good = (RECON / "statement-clean.csv").read_text(encoding="utf-8")
    reply = json.loads(reconcile_json("nonsense", good))
    assert reply["ok"] is False
    assert reply["error"].startswith("Your records file:")
    reply = json.loads(reconcile_json(good, "nonsense"))
    assert reply["error"].startswith("The statement file:")


def test_export_rulebook_writes_every_year_as_json(tmp_path: Path) -> None:
    target = tmp_path / "rules.json"
    export_rulebook(REPO_ROOT / "rules", target)
    book = json.loads(target.read_text(encoding="utf-8"))
    assert set(book) == {"2025-26", "2026-27"}
    assert load_rules_data(book["2025-26"]).law == "Income-tax Act, 1961"
    assert load_rules_data(book["2026-27"]).law == "Income-tax Act, 2025"


def _filing_json(tmp_path: Path) -> str:
    target = tmp_path / "filing.json"
    export_filing(FILING_RULES, FLOW_DIR, target)
    return target.read_text(encoding="utf-8")


def _answers_json(value: bool = False) -> str:
    raw = yaml.safe_load(FILING_RULES.read_text(encoding="utf-8"))
    keys = {
        d["key"]
        for year in raw["years"].values()
        for form in year["forms"].values()
        for d in form["disqualifiers"]
    }
    return json.dumps(dict.fromkeys(sorted(keys), value))


def test_summary_json_returns_nine_blocks_a_form_and_a_guide(tmp_path: Path) -> None:
    request = json.dumps({"salary_gross_paise": 150_000_000, "tds_paise": 10_000_000})
    reply = json.loads(summary_json(request, RULES_TEXT, _filing_json(tmp_path), _answers_json()))
    assert reply["ok"] is True
    assert len(reply["summary"]["blocks"]) == 9
    assert reply["summary"]["form"] is not None
    assert reply["guide"]["form"] == reply["summary"]["form"]
    assert reply["guide"]["notices"]


def test_summary_json_has_no_guide_when_no_form_fits(tmp_path: Path) -> None:
    request = json.dumps({"salary_gross_paise": 150_000_000})
    answers = _answers_json(True)
    reply = json.loads(summary_json(request, RULES_TEXT, _filing_json(tmp_path), answers))
    assert reply["ok"] is True
    assert reply["summary"]["form"] is None
    assert reply["guide"] is None


def test_summary_json_reports_problems_instead_of_raising(tmp_path: Path) -> None:
    filing = _filing_json(tmp_path)
    for request, answers in [
        ("not json", _answers_json()),
        (json.dumps({"salary_gross_paise": 1}), "not json"),
        (json.dumps({"salary_gross_paise": 1}), json.dumps({"x": "yes"})),
    ]:
        reply = json.loads(summary_json(request, RULES_TEXT, filing, answers))
        assert reply["ok"] is False
        assert reply["error"]
    assert json.loads(summary_json("{}", RULES_TEXT, "{}", "{}"))["ok"] is False


def test_summary_json_includes_the_reconciliation_note(tmp_path: Path) -> None:
    note = json.dumps({"matched": 1, "flags": 2, "statement_tax_total_paise": 5})
    request = json.dumps({"salary_gross_paise": 150_000_000})
    filing = _filing_json(tmp_path)
    reply = json.loads(summary_json(request, RULES_TEXT, filing, _answers_json(), note))
    assert any("2 difference" in w for w in reply["summary"]["warnings"])


def test_export_filing_writes_rules_and_flows(tmp_path: Path) -> None:
    document = json.loads(_filing_json(tmp_path))
    assert set(document["flows"]) == {"ITR-1", "ITR-2"}
    assert "2025-26" in document["rules"]["years"]
