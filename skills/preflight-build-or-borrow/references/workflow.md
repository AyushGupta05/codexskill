# Workflow

## Goal

Return the smallest useful decision memo that prevents unnecessary greenfield work.

## Pipeline

1. Normalize the request
2. Generate multiple search queries
3. Gather repo and package candidates
4. Merge and deduplicate the evidence
5. Score candidates
6. Derive crowding, reuse, and wedge signals
7. Render memo plus JSON

## Search Order

Preferred:

1. GitHub MCP
2. Grep MCP
3. General GitHub/web search fallback
4. Package registry checks when the problem obviously looks library-shaped

## Evidence To Capture

- repo or package name
- one-line intent summary
- source URL
- freshness or maintenance signal
- license signal
- adoption/credibility signal
- why it matters for the decision

## Stop Condition

Stop once you can support a confident forced-choice verdict. Do not keep searching just to make the response longer.
