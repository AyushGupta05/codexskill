#!/usr/bin/env python3
"""Normalize a preflight request into a stable JSON shape."""

from __future__ import annotations

import argparse
import json
import re
import sys
from typing import Any

STACK_KEYWORDS = [
    "python",
    "typescript",
    "javascript",
    "node",
    "react",
    "next.js",
    "nextjs",
    "go",
    "rust",
    "postgres",
    "supabase",
    "sqlite",
    "django",
    "fastapi",
    "flask",
    "rails",
    "laravel",
]

CONSTRAINT_KEYWORDS = [
    "self-hosted",
    "open source",
    "free",
    "privacy-first",
    "offline",
    "air-gapped",
    "b2b",
    "b2c",
    "enterprise",
    "on-prem",
    "low-code",
    "no-code",
    "single-tenant",
    "multi-tenant",
    "hipaa",
    "gdpr",
    "compliance",
]

IDEA_PREFIXES = [
    r"^i want to build\s+",
    r"^should i build\s+",
    r"^can you do a preflight for\s+",
    r"^before we build\s+",
    r"^help me decide whether to build\s+",
]


def _load_payload(path: str | None) -> dict[str, Any]:
    if path:
        with open(path, "r", encoding="utf-8") as handle:
            return json.load(handle)
    raw = sys.stdin.read().strip()
    if not raw:
        return {}
    return json.loads(raw)


def _clean_text(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def _dedupe(values: list[str]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for value in values:
        clean = _clean_text(value).strip(".,;: ")
        if not clean:
            continue
        lowered = clean.lower()
        if lowered in seen:
            continue
        seen.add(lowered)
        ordered.append(clean)
    return ordered


def _first_sentence(prompt: str) -> str:
    head = re.split(r"[.?!\n]", prompt, maxsplit=1)[0]
    candidate = head.strip()
    for pattern in IDEA_PREFIXES:
        candidate = re.sub(pattern, "", candidate, flags=re.IGNORECASE)
    candidate = re.sub(
        r"\b(do a preflight|check whether|tell me whether|is there already)\b.*$",
        "",
        candidate,
        flags=re.IGNORECASE,
    )
    candidate = re.sub(r"^(a|an|the)\s+", "", candidate, flags=re.IGNORECASE)
    return _clean_text(candidate)


def _extract_user_type(prompt: str) -> str:
    patterns = [
        r"\bfor ([^.,;\n]+?)(?:\s+with\b|\s+who\b|\s+that\b|\s+using\b|[.?!,\n]|$)",
        r"\btargeting ([^.,;\n]+?)(?:\s+with\b|\s+who\b|\s+that\b|\s+using\b|[.?!,\n]|$)",
        r"\baimed at ([^.,;\n]+?)(?:\s+with\b|\s+who\b|\s+that\b|\s+using\b|[.?!,\n]|$)",
        r"\bused by ([^.,;\n]+?)(?:\s+with\b|\s+who\b|\s+that\b|\s+using\b|[.?!,\n]|$)",
    ]
    for pattern in patterns:
        match = re.search(pattern, prompt, flags=re.IGNORECASE)
        if match:
            return _clean_text(match.group(1))
    return ""


def _extract_feature_phrases(prompt: str) -> list[str]:
    features: list[str] = []

    for line in prompt.splitlines():
        stripped = line.strip()
        if re.match(r"^[-*]\s+", stripped) or re.match(r"^\d+\.\s+", stripped):
            features.append(re.sub(r"^[-*\d.\s]+", "", stripped))

    feature_patterns = [
        r"\bmust have ([^.\n]+)",
        r"\bneeds ([^.\n]+)",
        r"\bincludes? ([^.\n]+)",
        r"\bwith ([^.\n]+)",
    ]
    for pattern in feature_patterns:
        for match in re.finditer(pattern, prompt, flags=re.IGNORECASE):
            features.extend(re.split(r",| and ", match.group(1)))

    return _dedupe(features)


def _extract_stack_preferences(prompt: str, existing: list[str]) -> list[str]:
    found = list(existing)
    lowered = prompt.lower()
    for keyword in STACK_KEYWORDS:
        if keyword in lowered:
            found.append(keyword)
    return _dedupe(found)


def _extract_constraints(prompt: str, existing: list[str]) -> list[str]:
    found = list(existing)
    lowered = prompt.lower()
    for keyword in CONSTRAINT_KEYWORDS:
        if keyword in lowered:
            found.append(keyword)
    constraint_patterns = [
        r"\bwithout ([^.\n]+)",
        r"\bno ([^.\n]+)",
        r"\bunder ([^.\n]+)",
    ]
    for pattern in constraint_patterns:
        for match in re.finditer(pattern, prompt, flags=re.IGNORECASE):
            found.append(match.group(0))
    return _dedupe(found)


def _extract_differentiator(prompt: str) -> str:
    patterns = [
        r"\b(?:differentiator|difference|wedge|unique angle|what makes this different)\b[: ]+([^.\n]+)",
        r"\bbut for ([^.\n]+)",
        r"\bexcept it ([^.\n]+)",
    ]
    for pattern in patterns:
        match = re.search(pattern, prompt, flags=re.IGNORECASE)
        if match:
            return _clean_text(match.group(1))
    return ""


def normalize_request(payload: dict[str, Any]) -> dict[str, Any]:
    prompt = _clean_text(str(payload.get("prompt", "")))
    idea = _clean_text(str(payload.get("idea", ""))) or _first_sentence(prompt)
    user_type = _clean_text(str(payload.get("user_type", ""))) or _extract_user_type(prompt)
    core_features = _dedupe(
        [str(item) for item in payload.get("core_features", [])]
        + _extract_feature_phrases(prompt)
    )
    stack_preferences = _extract_stack_preferences(
        prompt,
        [str(item) for item in payload.get("stack_preferences", [])],
    )
    constraints = _extract_constraints(
        prompt,
        [str(item) for item in payload.get("constraints", [])],
    )
    claimed_differentiator = _clean_text(
        str(payload.get("claimed_differentiator", ""))
    ) or _extract_differentiator(prompt)

    normalized = {
        "idea": idea,
        "user_type": user_type,
        "core_features": core_features,
        "stack_preferences": stack_preferences,
        "constraints": constraints,
        "claimed_differentiator": claimed_differentiator,
        "original_prompt": prompt,
    }
    return normalized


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
    result = normalize_request(payload)
    json.dump(result, sys.stdout, indent=2 if args.pretty else None)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
