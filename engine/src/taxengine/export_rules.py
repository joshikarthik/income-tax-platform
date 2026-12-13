"""Turn the rules YAML file(s) into JSON for the web app, after checking they are valid."""

import json
import sys
from pathlib import Path

import yaml

from taxengine.rulebook import load_rulebook
from taxengine.rules import load_rules_data


def export_rules(source: Path, target: Path) -> None:
    raw = yaml.safe_load(source.read_text(encoding="utf-8"))
    load_rules_data(raw)  # raises RulesError (a ValueError) if anything is wrong; writes nothing
    target.write_text(json.dumps(raw, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def export_rulebook(directory: Path, target: Path) -> None:
    """Write every year's rules into one JSON file, keyed by income year."""
    load_rulebook(directory)  # validates every file, the names and the years; raises if wrong
    book: dict[str, object] = {}
    for path in sorted(directory.glob("*.yaml")):
        if path.name == "section-map.yaml":
            continue
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
        book[str(raw["income_year"])] = raw
    target.write_text(json.dumps(book, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> None:
    if len(sys.argv) != 3:
        sys.exit("usage: python -m taxengine.export_rules RULES.yaml|RULES_FOLDER OUT.json")
    source = Path(sys.argv[1])
    if source.is_dir():
        export_rulebook(source, Path(sys.argv[2]))
    else:
        export_rules(source, Path(sys.argv[2]))


if __name__ == "__main__":
    main()
