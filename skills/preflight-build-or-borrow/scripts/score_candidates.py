#!/usr/bin/env python3
"""Score candidates and derive a build-or-borrow verdict."""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from typing import Any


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


def _parse_datetime(value: str) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except Exception:
        return None


def _score_overlap(request_tokens: list[str], candidate_text: str, maximum: int) -> tuple[int, list[str]]:
    if not request_tokens:
        return 0, []
    candidate_tokens = set(_tokenize(candidate_text))
    matched = [token for token in request_tokens if token in candidate_tokens]
    ratio = len(set(matched)) / max(1, len(set(request_tokens)))
    score = min(maximum, int(math.ceil(ratio * maximum)))
    return score, sorted(set(matched))


def _feature_matches(feature_tokens: list[str], candidate_tokens: set[str]) -> bool:
    if not feature_tokens:
        return False
    matched_count = sum(1 for token in feature_tokens if token in candidate_tokens)
    if len(feature_tokens) == 1:
        return matched_count == 1
    threshold = max(2, int(math.ceil(len(feature_tokens) * 0.6)))
    return matched_count >= threshold


def _score_maintenance(candidate: dict[str, Any]) -> int:
    if candidate.get("archived"):
        return 0
    updated_at = _parse_datetime(candidate.get("updated_at", ""))
    if not updated_at:
        return 1
    now = datetime.now(timezone.utc)
    age_days = (now - updated_at.astimezone(timezone.utc)).days
    if age_days <= 120:
        return 4
    if age_days <= 365:
        return 3
    if age_days <= 730:
        return 2
    return 1


def _score_adoption(candidate: dict[str, Any]) -> int:
    if candidate.get("candidate_type") == "package":
        downloads = int(candidate.get("downloads", 0))
        if downloads >= 100000:
            return 3
        if downloads >= 10000:
            return 2
        return 1 if downloads > 0 else 0
    stars = int(candidate.get("stars", 0))
    if stars >= 5000:
        return 3
    if stars >= 500:
        return 2
    return 1 if stars > 25 else 0


def _score_docs(candidate: dict[str, Any]) -> int:
    if len(candidate.get("readme_excerpt", "")) >= 120:
        return 2
    if len(candidate.get("description", "")) >= 30:
        return 1
    return 0


def _score_license(candidate: dict[str, Any], constraints: list[str]) -> int:
    license_name = (candidate.get("license") or "").lower()
    wants_permissive = any("open source" in item.lower() for item in constraints)
    self_hosted_reuse = any("self-hosted" in item.lower() for item in constraints)
    if not license_name:
        return 1
    if any(label in license_name for label in ["mit", "apache", "bsd", "unlicense"]):
        return 3
    if any(label in license_name for label in ["mpl", "lgpl"]):
        return 2
    if any(label in license_name for label in ["gpl", "agpl"]):
        if wants_permissive or self_hosted_reuse:
            return 2
        return 1
    return 1


def _score_adaptability(candidate: dict[str, Any]) -> int:
    if candidate.get("archived"):
        return 0
    if candidate.get("candidate_type") == "package":
        return 3
    if candidate.get("thin_wrapper"):
        return 1
    description = " ".join(
        [
            candidate.get("description", ""),
            candidate.get("readme_excerpt", ""),
            " ".join(candidate.get("topics", [])),
        ]
    ).lower()
    if any(token in description for token in ["plugin", "api", "sdk", "self-hosted", "headless"]):
        return 3
    return 2


def _describe_reason(candidate: dict[str, Any]) -> str:
    reasons: list[str] = []
    if candidate["scores"]["intent_overlap"] >= 4:
        reasons.append("high intent overlap")
    if candidate["scores"]["feature_overlap"] >= 4:
        reasons.append("strong feature coverage")
    if candidate["scores"]["maintenance"] >= 3:
        reasons.append("active maintenance")
    if candidate["scores"]["license_fit"] >= 2:
        reasons.append("workable license")
    if candidate["scores"]["adaptability"] >= 2:
        reasons.append("adaptable base")
    return ", ".join(reasons[:3]) or "partial overlap with some reuse signal"


def _determine_remaining_wedge(
    request: dict[str, Any],
    top_candidates: list[dict[str, Any]],
) -> str:
    differentiator = request.get("claimed_differentiator", "").strip()
    if differentiator:
        return differentiator

    unmet_counter: Counter[str] = Counter()
    features = [feature for feature in request.get("core_features", []) if feature]
    for feature in features:
        feature_tokens = _tokenize(feature)
        matched = False
        for candidate in top_candidates:
            candidate_text = " ".join(
                [
                    candidate.get("description", ""),
                    candidate.get("readme_excerpt", ""),
                    " ".join(candidate.get("topics", [])),
                ]
            )
            candidate_tokens = set(_tokenize(candidate_text))
            if _feature_matches(feature_tokens, candidate_tokens):
                matched = True
                break
        if not matched:
            unmet_counter[feature] += 1

    if unmet_counter:
        return f"Own the underserved feature set around {', '.join(unmet_counter.keys())}."
    if request.get("user_type"):
        return f"Own the workflow for {request['user_type']} rather than rebuilding the generic core."
    return "Differentiate through a narrower user workflow, distribution channel, or compliance layer."


def _build_verdict(
    request: dict[str, Any],
    candidates: list[dict[str, Any]],
    top_candidates: list[dict[str, Any]],
) -> tuple[str, str, list[str]]:
    reusable_packages = [
        candidate
        for candidate in candidates
        if candidate.get("candidate_type") == "package"
        and candidate["total_score"] >= 16
        and candidate["direct_overlap"] >= 6
        and candidate["scores"]["maintenance"] >= 3
        and candidate["scores"]["license_fit"] >= 2
    ]
    reusable_repos = [
        candidate
        for candidate in candidates
        if candidate.get("candidate_type") != "package"
        and candidate["total_score"] >= 16
        and candidate["direct_overlap"] >= 5
        and candidate["scores"]["maintenance"] >= 3
        and candidate["scores"]["adaptability"] >= 2
        and candidate["scores"]["license_fit"] >= 2
    ]
    crowding_candidates = [
        candidate
        for candidate in candidates
        if candidate["direct_overlap"] >= 4
    ]
    crowded_direct_matches = [
        candidate
        for candidate in candidates
        if candidate["direct_overlap"] >= 6
    ]
    has_clear_wedge = bool(
        request.get("claimed_differentiator")
        or request.get("user_type")
        or request.get("constraints")
    )
    crowding_risk = "low"
    if (
        len(crowded_direct_matches) >= 2
        or len(crowding_candidates) >= 3
        or (len(crowding_candidates) >= 2 and not has_clear_wedge)
    ):
        crowding_risk = "high"
    elif len(crowding_candidates) >= 2 or reusable_repos or reusable_packages:
        crowding_risk = "medium"

    rationale: list[str] = []

    if crowding_risk == "high" and not has_clear_wedge:
        rationale.append("the category looks crowded and the wedge is weak")
        return "skip_or_pivot", crowding_risk, rationale

    if reusable_packages:
        rationale.append("packages already cover most of the technical need")
        return "use_package_stack", crowding_risk, rationale

    if reusable_repos:
        rationale.append("a strong maintained base already exists")
        return "fork_existing", crowding_risk, rationale

    if crowding_risk in {"medium", "high"} and has_clear_wedge:
        rationale.append("there is overlap, but the best path is a narrower wedge")
        return "build_narrower_wedge", crowding_risk, rationale

    if top_candidates and top_candidates[0]["direct_overlap"] >= 6:
        rationale.append("overlap exists, but the existing options are not strong enough to reuse directly")
        return "build_narrower_wedge", crowding_risk, rationale

    rationale.append("search did not surface a strong direct substitute")
    return "build", crowding_risk, rationale


def _confidence_level(
    queries: list[dict[str, Any]],
    candidates: list[dict[str, Any]],
    warnings: list[str],
) -> str:
    if warnings:
        return "low"
    if len(queries) >= 4 and len(candidates) >= 6:
        return "high"
    if len(candidates) >= 3:
        return "medium"
    return "low"


def score_candidates(payload: dict[str, Any]) -> dict[str, Any]:
    request = payload.get("normalized_request", {})
    candidates = [dict(candidate) for candidate in payload.get("candidates", [])]
    queries = payload.get("queries", [])
    warnings = list(payload.get("warnings", []))

    request_tokens = _tokenize(request.get("idea", ""))
    feature_entries = request.get("core_features", [])

    for candidate in candidates:
        candidate_text = " ".join(
            [
                candidate.get("name", ""),
                candidate.get("description", ""),
                candidate.get("readme_excerpt", ""),
                " ".join(candidate.get("topics", [])),
            ]
        )
        candidate_tokens = set(_tokenize(candidate_text))
        intent_overlap, matched_terms = _score_overlap(request_tokens, candidate_text, maximum=5)

        feature_hits = 0
        for feature in feature_entries:
            feature_tokens = _tokenize(feature)
            if not feature_tokens:
                continue
            if _feature_matches(feature_tokens, candidate_tokens):
                feature_hits += 1
        feature_overlap = 0
        if feature_entries:
            ratio = feature_hits / max(1, len(feature_entries))
            feature_overlap = int(math.ceil(ratio * 5))
        else:
            feature_overlap = max(0, intent_overlap - 1)

        scores = {
            "intent_overlap": intent_overlap,
            "feature_overlap": feature_overlap,
            "maintenance": _score_maintenance(candidate),
            "adoption": _score_adoption(candidate),
            "docs": _score_docs(candidate),
            "license_fit": _score_license(candidate, request.get("constraints", [])),
            "adaptability": _score_adaptability(candidate),
        }
        total_score = sum(scores.values())
        candidate["scores"] = scores
        candidate["direct_overlap"] = scores["intent_overlap"] + scores["feature_overlap"]
        candidate["matched_terms"] = matched_terms
        candidate["total_score"] = total_score
        candidate["reason"] = _describe_reason(candidate)

    candidates.sort(
        key=lambda item: (
            -item["direct_overlap"],
            -item["total_score"],
            -item.get("stars", 0),
            item.get("archived", False),
        )
    )

    top_candidates = candidates[:5]
    verdict, crowding_risk, verdict_rationale = _build_verdict(request, candidates, top_candidates)
    remaining_wedge = _determine_remaining_wedge(request, top_candidates)
    confidence = _confidence_level(queries, candidates, warnings)

    key_risks: list[str] = []
    if confidence == "low":
        key_risks.append("Search coverage is limited, so the verdict is directional rather than definitive.")
    if crowding_risk == "high":
        key_risks.append("The category appears crowded, so differentiation risk is real.")
    if any(candidate["scores"]["license_fit"] <= 1 for candidate in top_candidates):
        key_risks.append("At least one promising candidate has a restrictive or unclear license.")
    if not top_candidates:
        key_risks.append("No strong public candidate surfaced from the current search plan.")

    recommendation_map = {
        "build": "Build the idea, but stay disciplined around the narrow wedge and avoid feature sprawl.",
        "build_narrower_wedge": "Do not ship the broad idea. Reframe it around the narrowest underserved workflow.",
        "fork_existing": "Start from the best existing repo instead of rebuilding the generic core.",
        "use_package_stack": "Use existing packages and spend effort on composition, UX, or domain logic instead of inventing new infrastructure.",
        "skip_or_pivot": "Do not start with this broad concept. Pivot to a sharper wedge or adjacent workflow.",
    }
    next_action_map = {
        "build": "Write a starter spec focused on the wedge and the first milestone only.",
        "build_narrower_wedge": "Rewrite the idea as a narrower product thesis and search that wedge before implementation.",
        "fork_existing": "Inspect the top repo and draft a delta plan against your target workflow and stack.",
        "use_package_stack": "Pick the package stack, spike the integration, and only build the missing layer.",
        "skip_or_pivot": "List adjacent user workflows with sharper pain and rerun Preflight on the best one.",
    }

    decision = {
        "verdict": verdict,
        "confidence": confidence,
        "crowding_risk": crowding_risk,
        "reuse_viability": "high" if verdict in {"fork_existing", "use_package_stack"} else "medium" if top_candidates else "low",
        "recommended_wedge": remaining_wedge,
        "verdict_rationale": verdict_rationale,
        "recommendation": recommendation_map[verdict],
        "next_action": next_action_map[verdict],
        "top_candidates": [
            {
                "name": candidate.get("full_name") or candidate.get("name"),
                "reason": candidate.get("reason"),
                "score": candidate.get("total_score"),
                "url": candidate.get("url"),
            }
            for candidate in top_candidates
        ],
        "key_risks": key_risks,
    }

    result = {
        "normalized_request": request,
        "queries": queries,
        "candidates": candidates,
        "decision": decision,
        "warnings": warnings,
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
    result = score_candidates(payload)
    json.dump(result, sys.stdout, indent=2 if args.pretty else None)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
