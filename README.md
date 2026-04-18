# Preflight: Build-or-Borrow for Codex

`preflight-build-or-borrow` is a focused Codex skill for the moment before implementation starts.

Its job is simple:

- check whether similar repos, products, or packages already exist
- judge whether the best move is to build, narrow the wedge, fork/adapt, use packages, or skip
- return a short evidence-backed decision memo plus stable JSON for follow-on skills

It is not a generic market-research generator, a web app, or a plugin-first project.

## What This Repo Includes

- one installable Codex skill at `skills/preflight-build-or-borrow`
- compact reference docs that keep `SKILL.md` opinionated but lean
- deterministic JSON-in/JSON-out scripts for normalization, queries, scoring, and rendering
- examples and offline eval fixtures so the behavior can be regression-tested

## When To Use It

Use this skill when the user is asking things like:

- "I want to build X. Is there already an open-source version?"
- "Should I build this from scratch or fork something?"
- "Before we code this, check whether the space is already crowded."
- "Can we do a build-or-borrow pass on this product idea?"

Do not use it for:

- debugging
- code review
- ongoing implementation work
- broad startup research with no software-build decision attached

## Why This Is Different

Most "research" skills produce a long report.

This one is designed to stop wasted greenfield work. The default output is a short decision memo with a forced verdict:

- `build`
- `build_narrower_wedge`
- `fork_existing`
- `use_package_stack`
- `skip_or_pivot`

It also emits machine-readable JSON so a later skill can pick up the recommendation and continue.

## Install

Manual:

```bash
mkdir -p "${CODEX_HOME:-$HOME/.codex}/skills"
cp -R skills/preflight-build-or-borrow "${CODEX_HOME:-$HOME/.codex}/skills/"
```

Helper script:

```bash
./skill.sh install
```

Windows manual copy:

```powershell
New-Item -ItemType Directory -Force "$HOME\\.codex\\skills" | Out-Null
Copy-Item -Recurse .\\skills\\preflight-build-or-borrow "$HOME\\.codex\\skills\\preflight-build-or-borrow"
```

## Example Prompts

- "I want to build an AI PR review dashboard for small engineering teams. Do a preflight first."
- "Before we code a Calendly clone for therapists, tell me if there are already strong OSS options."
- "Should I build a bespoke retry queue for my Node app or just use an existing package stack?"
- "I want a self-hosted alternative to a lightweight CRM for solo consultants. Is there something worth forking?"
- "I have an idea for an internal Slack summarizer for legal teams. Is there actually a wedge here?"

## Sample Output

```md
# Verdict
Fork/adapt an existing repo.

# Confidence
Medium

# Why
Two maintained repos already cover most of the scheduling and booking flow. Your wedge is the therapist-specific intake and compliance layer, not the booking engine itself.

# Best Existing Options
- Repo A: strong booking core, permissive license, active maintenance
- Repo B: thinner but easier to adapt for solo practices

# Recommendation
Fork the stronger scheduling base and build a therapist workflow layer on top.

# Next Move
Inspect the top repo for auth, calendar sync, and intake-form gaps before writing new product code.
```

The scripts also emit JSON shaped like:

```json
{
  "verdict": "fork_existing",
  "confidence": "medium",
  "top_candidates": [
    {
      "name": "example/repo",
      "reason": "High intent overlap, permissive license, recently maintained",
      "score": 20
    }
  ],
  "recommended_wedge": "Own the therapist workflow and intake experience, not the generic booking engine.",
  "next_action": "Inspect the top repo and write an adaptation delta plan."
}
```

## Repo Layout

This repository root is the `preflight-skill/` layout from the design brief:

- `examples/`: short before-and-after prompts people can copy into Codex
- `research/`: product rationale and evaluation notes for contributors
- `skills/preflight-build-or-borrow/`: the actual installable skill

## Notes On Search Backends

The skill is instruction-first and should work even without custom infrastructure.

- In Codex, prefer GitHub MCP and Grep MCP when available.
- The local CLI orchestrator falls back to GitHub repository search and optional npm package search.
- You can also inject candidates directly as JSON, which makes the scripts usable with MCP-collected evidence.

## Development Shortcuts

Run the end-to-end CLI:

```bash
echo '{"prompt":"I want to build an AI coding preflight tool for indie hackers."}' | python skills/preflight-build-or-borrow/scripts/preflight.py
```

Run the offline regression harness:

```bash
python skills/preflight-build-or-borrow/scripts/tests/run_regression.py
```
