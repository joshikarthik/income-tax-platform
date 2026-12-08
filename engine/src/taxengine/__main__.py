"""Print the explanation trace for a scenario file.

Usage (from the engine folder):
    uv run python -m taxengine ../docs/scenarios/S01-salaried-15-lakh.yaml
"""

import sys
from pathlib import Path

from taxengine.money import format_inr
from taxengine.pipeline import compare_regimes
from taxengine.rules import load_rules
from taxengine.scenarios import load_scenario
from taxengine.trace import format_trace


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: python -m taxengine <scenario.yaml>")
        return 2
    rules = load_rules(Path(__file__).resolve().parents[3] / "rules" / "fy2025-26.yaml")
    scenario = load_scenario(Path(argv[1]))
    comparison = compare_regimes(scenario.inputs, rules)
    for result in (comparison.new, comparison.old):
        print(f"=== {result.regime.upper()} REGIME ===")
        print(format_trace(result.trace))
        print()
    if comparison.cheaper == "same":
        print("Both regimes give the same tax.")
    else:
        print(
            f"The {comparison.cheaper} regime is cheaper by {format_inr(comparison.saving_paise)}."
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
