#!/usr/bin/env python3
"""Build search queries from a normalized preflight request."""

from __future__ import annotations

import argparse
import json
import re
import sys
from typing import Any

SYNONYMS = {
    "ai": ["agent", "assistant", "copilot"],
    "assistant": ["agent", "copilot", "automation"],
    "dashboard": ["analytics", "observability", "control panel"],
    "wiki": ["knowledge base", "docs portal"],
    "scheduler": ["booking", "appointments", "calendar"],
    "crm": ["pipeline", "contacts", "deal tracker"],
    "preflight": ["feasibility", "build or borrow", "idea validation"],
    "queue": ["job runner", "task queue", "worker"],
    "summarizer": ["digest", "briefing", "recap"],
}


def _load_payload(path: str | None) -> dict[str, Any]:
    if path:
        with open(path, "r", encoding="utf-8") as handle:
            return json.load(handle)
    raw = sys.stdin.read().strip()
    if not raw:
        return {}
    return json.loads(raw)


def _tokenize(value: str) -> list[str]:
    return re.findall(r"[a-z0-9][a-z0-9+.-]*", value.lower())


def _compressed_phrase(idea: str) -> str:
    stopwords = {
        "a",
        "an",
        "the",
        "for",
        "to",
        "of",
        "and",
        "or",
        "with",
        "before",
        "build",
        "generic",
        "custom",
        "bespoke",
        "internal",
        "own",
        "new",
    }
    tokens = [token for token in _tokenize(idea) if token not in stopwords]
    return " ".join(tokens[:6])


def _alternate_phrase(idea: str) -> str:
    tokens = _tokenize(idea)
    expanded: list[str] = []
    for token in tokens:
        if token in SYNONYMS:
            expanded.append(SYNONYMS[token][0])
        else:
            expanded.append(token)
    return " ".join(expanded[:8])


def _feature_phrase(features: list[str]) -> str:
    if not features:
        return ""
    trimmed = [feature.strip() for feature in features if feature.strip()]
    return " ".join(trimmed[:3])


def _join_unique_parts(parts: list[str]) -> str:
    ordered: list[str] = []
    lowered: set[str] = set()
    for part in parts:
        clean = part.strip()
        if not clean:
            continue
        key = clean.lower()
        if key in lowered:
            continue
        lowered.add(key)
        ordered.append(clean)
    return " ".join(ordered)


def _should_check_packages(normalized: dict[str, Any]) -> bool:
    text = " ".join(
        [
            normalized.get("idea", ""),
            normalized.get("original_prompt", ""),
            " ".join(normalized.get("core_features", [])),
        ]
    ).lower()
    tokens = set(_tokenize(text))
    package_words = [
        "package",
        "library",
        "sdk",
        "module",
        "queue",
        "retry",
        "parser",
        "orm",
        "component",
        "plugin",
        "middleware",
    ]
    return any(
        (word in tokens) if " " not in word else (word in text)
        for word in package_words
    )


def build_queries(normalized: dict[str, Any]) -> dict[str, Any]:
    idea = normalized.get("idea", "").strip()
    features = normalized.get("core_features", [])
    user_type = normalized.get("user_type", "").strip()
    differentiator = normalized.get("claimed_differentiator", "").strip()

    plain_query = idea
    if user_type and user_type.lower() not in idea.lower():
        plain_query = f"{plain_query} for {user_type}"

    compressed = _compressed_phrase(idea)
    feature_phrase = _feature_phrase(features)
    alternate = _alternate_phrase(idea or feature_phrase or plain_query)

    queries = [
        {
            "style": "plain_english",
            "query": f"{plain_query} open source",
        },
        {
            "style": "compressed_noun_phrase",
            "query": f"{compressed} open source".strip(),
        },
        {
            "style": "feature_based",
            "query": _join_unique_parts(
                [
                    compressed,
                    "" if feature_phrase.lower() in compressed.lower() else feature_phrase,
                    "open source",
                ]
            ),
        },
        {
            "style": "alternate_terminology",
            "query": f"{alternate} open source alternative".strip(),
        },
    ]

    if differentiator:
        queries.append(
            {
                "style": "differentiator_probe",
                "query": f"{compressed} {differentiator} open source".strip(),
            }
        )

    package_queries: list[dict[str, str]] = []
    if _should_check_packages(normalized):
        stack_preferences = normalized.get("stack_preferences", [])
        stack_hint = stack_preferences[0] if stack_preferences else "node"
        package_queries = [
            {
                "style": "package_lookup",
                "query": f"{compressed} {stack_hint} package".strip(),
            },
            {
                "style": "package_feature_lookup",
                "query": f"{feature_phrase or compressed} npm package".strip(),
            },
        ]

    result = {
        "normalized_request": normalized,
        "queries": queries,
        "package_queries": package_queries,
        "search_strategy": {
            "check_packages": bool(package_queries),
            "query_count": len(queries),
        },
    }
    return result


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
    result = build_queries(payload)
    json.dump(result, sys.stdout, indent=2 if args.pretty else None)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
