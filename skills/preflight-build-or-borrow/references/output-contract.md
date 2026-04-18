# Output Contract

Every run must return both a human-readable memo and machine-readable JSON.

## Human Memo

Use these sections by default:

1. `Verdict`
2. `Confidence`
3. `Why`
4. `Best existing options`
5. `Key risks`
6. `Recommendation`
7. `Next move`

Keep each section short. The memo should read like a decision note, not a report.

## JSON Shape

```json
{
  "verdict": "fork_existing",
  "confidence": "medium",
  "top_candidates": [
    {
      "name": "owner/repo",
      "reason": "High overlap and active maintenance",
      "score": 20,
      "url": "https://github.com/owner/repo"
    }
  ],
  "recommended_wedge": "Own the domain-specific workflow instead of rebuilding the generic base.",
  "key_risks": [
    "License still needs review",
    "Search coverage is strong on GitHub but weaker for commercial tools"
  ],
  "next_action": "Inspect the top candidate and draft an adaptation plan."
}
```

## Optional Appendix

Only include an appendix when it materially helps:

- mini market brief
- proposed wedge
- first implementation handoff
