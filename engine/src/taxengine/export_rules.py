"""Turn the rules YAML file into JSON for the web app, after checking it is valid."""

import json
import sys
from pathlib import Path

import yaml

from taxengine.rules import load_rules_data


def export_rules(source: Path, target: Path) -> None:
    raw = yaml.safe_load(source.read_text(encoding="utf-8"))
    load_rules_data(raw)  # raises RulesError (a ValueError) if anything is wrong; writes nothing
    target.write_text(json.dumps(raw, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> None:
    if len(sys.argv) != 3:
        sys.exit("usage: python -m taxengine.export_rules RULES.yaml OUT.json")
    export_rules(Path(sys.argv[1]), Path(sys.argv[2]))


if __name__ == "__main__":
    main()
