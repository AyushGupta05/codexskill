#!/usr/bin/env python3
"""Merge and deduplicate candidate evidence."""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime
from typing import Any

WRAPPER_KEYWORDS = [
    "boilerplate",
    "starter",
    "template",
    "awesome",
    "list",
    "wrapper",
]


def _load_payload(path: str | None) -> dict[str, Any]:
    if path:
        with open(path, "r", encoding="utf-8") as handle:
            return json.load(handle)
    raw = sys.stdin.read().strip()
    if not raw:
        return {}
    return json.loads(raw)


def _safe_datetime(value: str) -> datetime:
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except Exception:
        return datetime.min


def _normalize_candidate(candidate: dict[str, Any]) -> dict[str, Any]:
    source = candidate.get("source", "unknown")
    default_type = "package" if source in {"npm", "pypi", "crates"} else "repo"
    normalized = {
        "source": source,
        "candidate_type": candidate.get("candidate_type", default_type),
        "name": candidate.get("name") or candidate.get("full_name") or "unknown",
        "full_name": candidate.get("full_name") or candidate.get("name") or "unknown",
        "url": candidate.get("url") or candidate.get("html_url") or "",
        "description": candidate.get("description") or "",
        "topics": candidate.get("topics") or [],
        "license": candidate.get("license") or "",
        "updated_at": candidate.get("updated_at") or candidate.get("pushed_at") or "",
        "stars": int(candidate.get("stars") or candidate.get("stargazers_count") or 0),
        "downloads": int(candidate.get("downloads") or 0),
        "fork": bool(candidate.get("fork", False)),
        "archived": bool(candidate.get("archived", False)),
        "readme_excerpt": candidate.get("readme_excerpt") or "",
        "matched_queries": list(candidate.get("matched_queries") or []),
        "source_notes": list(candidate.get("source_notes") or []),
    }

    text = " ".join(
        [
            normalized["name"],
            normalized["description"],
            normalized["readme_excerpt"],
        ]
    ).lower()
    normalized["thin_wrapper"] = any(keyword in text for keyword in WRAPPER_KEYWORDS)
    return normalized


def _dedupe_key(candidate: dict[str, Any]) -> str:
    if candidate["source"] == "github":
        return candidate["full_name"].lower()
    return f'{candidate["source"]}:{candidate["full_name"].lower()}'


def merge_candidates(payload: dict[str, Any]) -> dict[str, Any]:
    flat_candidates: list[dict[str, Any]] = []
    for key in ["candidates", "package_candidates"]:
        for candidate in payload.get(key, []):
            flat_candidates.append(_normalize_candidate(candidate))

    merged: dict[str, dict[str, Any]] = {}
    for candidate in flat_candidates:
        key = _dedupe_key(candidate)
        existing = merged.get(key)
        if not existing:
            merged[key] = candidate
            continue

        existing["stars"] = max(existing["stars"], candidate["stars"])
        existing["downloads"] = max(existing["downloads"], candidate["downloads"])
        existing["archived"] = existing["archived"] and candidate["archived"]
        if len(candidate["description"]) > len(existing["description"]):
            existing["description"] = candidate["description"]
        if len(candidate["readme_excerpt"]) > len(existing["readme_excerpt"]):
            existing["readme_excerpt"] = candidate["readme_excerpt"]
        if _safe_datetime(candidate["updated_at"]) > _safe_datetime(existing["updated_at"]):
            existing["updated_at"] = candidate["updated_at"]
        existing["matched_queries"] = sorted(
            set(existing["matched_queries"] + candidate["matched_queries"])
        )
        existing["source_notes"] = sorted(
            set(existing["source_notes"] + candidate["source_notes"])
        )
        existing["topics"] = sorted(set(existing["topics"] + candidate["topics"]))
        existing["thin_wrapper"] = existing["thin_wrapper"] or candidate["thin_wrapper"]

    merged_list = list(merged.values())
    merged_list.sort(
        key=lambda item: (
            item["archived"],
            item["thin_wrapper"],
            -len(item["matched_queries"]),
            -item["stars"],
            -item["downloads"],
            _safe_datetime(item["updated_at"]),
        )
    )

    result = {
        "normalized_request": payload.get("normalized_request", {}),
        "queries": payload.get("queries", []),
        "package_queries": payload.get("package_queries", []),
        "candidates": merged_list,
        "stats": {
            "raw_candidate_count": len(flat_candidates),
            "merged_candidate_count": len(merged_list),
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
    result = merge_candidates(payload)
    json.dump(result, sys.stdout, indent=2 if args.pretty else None)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
