#!/usr/bin/env python3
"""Render a memo and stable JSON from a scored preflight decision."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any

VERDICT_LABELS = {
    "build": "Build",
    "build_narrower_wedge": "Build a narrower wedge",
    "fork_existing": "Fork/adapt an existing repo",
    "use_package_stack": "Use a package stack",
    "skip_or_pivot": "Skip or pivot",
}


def _load_payload(path: str | None) -> dict[str, Any]:
    if path:
        with open(path, "r", encoding="utf-8") as handle:
            return json.load(handle)
    raw = sys.stdin.read().strip()
    if not raw:
        return {}
    return json.loads(raw)


def render_output(payload: dict[str, Any]) -> dict[str, Any]:
    decision = payload.get("decision", {})
    candidates = payload.get("candidates", [])[:3]

    why_parts = list(decision.get("verdict_rationale", []))
    if decision.get("recommended_wedge"):
        why_parts.append(f"Best wedge: {decision['recommended_wedge']}")
    why = " ".join(why_parts).strip() or "The evidence is mixed, so treat this as a directional call."

    if candidates:
        best_existing_lines = [
            f"- {candidate.get('full_name') or candidate.get('name')}: {candidate.get('reason')}"
            for candidate in candidates
        ]
    else:
        best_existing_lines = ["- No strong candidate surfaced from the current evidence."]

    risk_lines = decision.get("key_risks") or ["No major risk surfaced beyond ordinary execution risk."]
    memo = "\n".join(
        [
            "# Verdict",
            VERDICT_LABELS.get(decision.get("verdict", ""), decision.get("verdict", "Unknown")),
            "",
            "# Confidence",
            str(decision.get("confidence", "low")).capitalize(),
            "",
            "# Why",
            why,
            "",
            "# Best existing options",
            *best_existing_lines,
            "",
            "# Key risks",
            *[f"- {risk}" for risk in risk_lines],
            "",
            "# Recommendation",
            decision.get("recommendation", ""),
            "",
            "# Next move",
            decision.get("next_action", ""),
        ]
    ).strip()

    decision_json = {
        "verdict": decision.get("verdict"),
        "confidence": decision.get("confidence"),
        "top_candidates": decision.get("top_candidates", []),
        "recommended_wedge": decision.get("recommended_wedge"),
        "key_risks": decision.get("key_risks", []),
        "next_action": decision.get("next_action"),
    }

    return {
        "memo_markdown": memo,
        "decision_json": decision_json,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", help="Read JSON input from a file instead of stdin.")
    parser.add_argument(
        "--pretty",
        action="store_true",
        help="Pretty-print the JSON result.",
    )
    args = parser.parse_args()

    payload = _load_payload(args.input)
    result = render_output(payload)
    json.dump(result, sys.stdout, indent=2 if args.pretty else None)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
