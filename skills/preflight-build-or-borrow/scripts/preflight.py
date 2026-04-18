#!/usr/bin/env python3
"""End-to-end orchestrator for the Preflight build-or-borrow workflow."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from build_queries import build_queries
from merge_candidates import merge_candidates
from normalize_input import normalize_request
from render_output import render_output
from score_candidates import score_candidates


def _load_payload(path: str | None, prompt: str | None) -> dict[str, Any]:
    if path:
        with open(path, "r", encoding="utf-8") as handle:
            return json.load(handle)
    if prompt:
        return {"prompt": prompt}
    raw = sys.stdin.read().strip()
    if not raw:
        return {}
    return json.loads(raw)


def _json_request(url: str, headers: dict[str, str] | None = None) -> Any:
    request = urllib.request.Request(
        url,
        headers=headers or {"User-Agent": "preflight-build-or-borrow"},
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        data = response.read().decode("utf-8")
    return json.loads(data)


def _text_request(url: str, headers: dict[str, str] | None = None) -> str:
    request = urllib.request.Request(
        url,
        headers=headers or {"User-Agent": "preflight-build-or-borrow"},
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        return response.read().decode("utf-8", errors="replace")


def _github_headers() -> dict[str, str]:
    headers = {
        "User-Agent": "preflight-build-or-borrow",
        "Accept": "application/vnd.github+json",
    }
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def _normalize_github_item(item: dict[str, Any], query_label: str) -> dict[str, Any]:
    license_name = ""
    if isinstance(item.get("license"), dict):
        license_name = item["license"].get("spdx_id") or item["license"].get("name") or ""
    topics = item.get("topics") or []
    return {
        "source": "github",
        "candidate_type": "repo",
        "name": item.get("name", ""),
        "full_name": item.get("full_name", ""),
        "url": item.get("html_url", ""),
        "description": item.get("description", "") or "",
        "topics": topics,
        "license": license_name,
        "updated_at": item.get("pushed_at") or item.get("updated_at") or "",
        "stars": item.get("stargazers_count", 0),
        "fork": item.get("fork", False),
        "archived": item.get("archived", False),
        "matched_queries": [query_label],
    }


def _search_github_api(query: str, per_page: int) -> list[dict[str, Any]]:
    params = urllib.parse.urlencode(
        {
            "q": query,
            "sort": "stars",
            "order": "desc",
            "per_page": per_page,
        }
    )
    url = f"https://api.github.com/search/repositories?{params}"
    payload = _json_request(url, headers=_github_headers())
    return payload.get("items", [])


def _fetch_github_repo(full_name: str) -> dict[str, Any] | None:
    try:
        url = f"https://api.github.com/repos/{full_name}"
        return _json_request(url, headers=_github_headers())
    except Exception:
        return None


def _search_github_web(query: str, per_page: int) -> list[dict[str, Any]]:
    encoded = urllib.parse.quote(query)
    url = f"https://github.com/search?q={encoded}&type=repositories"
    html = _text_request(url, headers={"User-Agent": "preflight-build-or-borrow"})
    slugs = re.findall(r'href="/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)"', html)
    unique: list[str] = []
    seen: set[str] = set()
    for slug in slugs:
        if slug.lower() in seen:
            continue
        if slug.count("/") != 1:
            continue
        seen.add(slug.lower())
        unique.append(slug)
        if len(unique) >= per_page:
            break
    items: list[dict[str, Any]] = []
    for slug in unique:
        repo = _fetch_github_repo(slug)
        if repo:
            items.append(repo)
    return items


def _search_npm(query: str, size: int) -> list[dict[str, Any]]:
    params = urllib.parse.urlencode({"text": query, "size": size})
    url = f"https://registry.npmjs.org/-/v1/search?{params}"
    payload = _json_request(url)
    results: list[dict[str, Any]] = []
    for item in payload.get("objects", []):
        package = item.get("package", {})
        results.append(
            {
                "source": "npm",
                "candidate_type": "package",
                "name": package.get("name", ""),
                "full_name": package.get("name", ""),
                "url": package.get("links", {}).get("npm", ""),
                "description": package.get("description", "") or "",
                "license": package.get("license", "") or "",
                "updated_at": package.get("date", "") or "",
                "downloads": item.get("score", {}).get("detail", {}).get("popularity", 0) * 100000,
                "matched_queries": [query],
            }
        )
    return results


def _fetch_readme_excerpt(full_name: str) -> str:
    url = f"https://api.github.com/repos/{full_name}/readme"
    headers = dict(_github_headers())
    headers["Accept"] = "application/vnd.github.raw+json"
    try:
        text = _text_request(url, headers=headers)
    except Exception:
        return ""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    excerpt = " ".join(lines[:8])
    return excerpt[:600]


def _enrich_readmes(candidates: list[dict[str, Any]], limit: int = 5) -> None:
    repos = [candidate for candidate in candidates if candidate.get("source") == "github"][:limit]
    for candidate in repos:
        if candidate.get("readme_excerpt"):
            continue
        candidate["readme_excerpt"] = _fetch_readme_excerpt(candidate["full_name"])


def _gather_candidates(search_plan: dict[str, Any], per_query: int) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str]]:
    repo_candidates: list[dict[str, Any]] = []
    package_candidates: list[dict[str, Any]] = []
    warnings: list[str] = []

    for query_info in search_plan.get("queries", []):
        query = query_info["query"]
        label = f'{query_info["style"]}:{query}'
        items: list[dict[str, Any]] = []
        try:
            items = _search_github_api(query, per_page=per_query)
        except urllib.error.HTTPError as error:
            warnings.append(f"GitHub API search failed for '{query}' with HTTP {error.code}.")
        except Exception as error:
            warnings.append(f"GitHub API search failed for '{query}': {error}.")

        if not items:
            try:
                items = _search_github_web(query, per_page=per_query)
            except Exception as error:
                warnings.append(f"GitHub web search fallback failed for '{query}': {error}.")

        for item in items:
            repo_candidates.append(_normalize_github_item(item, label))

    for query_info in search_plan.get("package_queries", []):
        query = query_info["query"]
        try:
            package_candidates.extend(_search_npm(query, size=per_query))
        except Exception as error:
            warnings.append(f"npm search failed for '{query}': {error}.")

    return repo_candidates, package_candidates, warnings


def run_preflight(payload: dict[str, Any], per_query: int = 5) -> dict[str, Any]:
    normalized = normalize_request(payload)
    search_plan = build_queries(normalized)

    if payload.get("candidates") or payload.get("package_candidates"):
        repo_candidates = list(payload.get("candidates", []))
        package_candidates = list(payload.get("package_candidates", []))
        warnings = list(payload.get("warnings", []))
    else:
        repo_candidates, package_candidates, warnings = _gather_candidates(search_plan, per_query=per_query)

    merge_input = {
        "normalized_request": normalized,
        "queries": search_plan.get("queries", []),
        "package_queries": search_plan.get("package_queries", []),
        "candidates": repo_candidates,
        "package_candidates": package_candidates,
        "warnings": warnings,
    }
    merged = merge_candidates(merge_input)
    _enrich_readmes(merged["candidates"])
    merged["warnings"] = warnings
    scored = score_candidates(merged)
    rendered = render_output(scored)

    return {
        "normalized_request": normalized,
        "queries": search_plan.get("queries", []),
        "package_queries": search_plan.get("package_queries", []),
        "search_stats": {
            "repo_candidates": len(repo_candidates),
            "package_candidates": len(package_candidates),
            "merged_candidates": len(merged.get("candidates", [])),
        },
        "warnings": warnings,
        "memo_markdown": rendered["memo_markdown"],
        "decision": rendered["decision_json"],
        "candidates": scored.get("candidates", []),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", help="Read JSON input from a file instead of stdin.")
    parser.add_argument("--prompt", help="Use a raw prompt string instead of JSON input.")
    parser.add_argument(
        "--per-query",
        type=int,
        default=5,
        help="Maximum number of candidates to request per search query.",
    )
    parser.add_argument(
        "--pretty",
        action="store_true",
        help="Pretty-print the JSON result.",
    )
    args = parser.parse_args()

    payload = _load_payload(args.input, args.prompt)
    result = run_preflight(payload, per_query=args.per_query)
    json.dump(result, sys.stdout, indent=2 if args.pretty else None)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
