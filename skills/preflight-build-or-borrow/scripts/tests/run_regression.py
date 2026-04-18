#!/usr/bin/env python3
"""Offline regression harness for Preflight fixture cases."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SCRIPT_DIR))

from preflight import run_preflight  # noqa: E402


def _load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def main() -> int:
    tests_dir = Path(__file__).resolve().parent
    eval_cases = _load_json(tests_dir / "eval_cases.json")
    golden_dir = tests_dir / "golden_outputs"

    failures: list[str] = []
    for case in eval_cases["cases"]:
        result = run_preflight(case["input"])
        golden = _load_json(golden_dir / f'{case["id"]}.json')

        actual = {
            "verdict": result["decision"]["verdict"],
            "confidence": result["decision"]["confidence"],
            "top_candidate_names": [
                candidate["name"] for candidate in result["decision"]["top_candidates"]
            ],
            "recommended_wedge": result["decision"]["recommended_wedge"],
            "next_action": result["decision"]["next_action"],
        }

        if actual != golden:
            failures.append(
                f"Case {case['id']} failed.\nExpected: {json.dumps(golden, indent=2)}\nActual:   {json.dumps(actual, indent=2)}"
            )

    if failures:
        print("\n\n".join(failures))
        return 1

    print(f"Passed {len(eval_cases['cases'])} regression cases.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
