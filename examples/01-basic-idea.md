# Example 01: Basic Idea Check

## Prompt

> I want to build an AI coding preflight tool that tells indie hackers whether to build, fork, or use packages before they start coding. Do a preflight pass first.

## Expected Shape

- verdict should usually land on `build` or `build_narrower_wedge`
- should surface adjacent repo categories, not just exact-name matches
- should propose a clear wedge instead of a generic "yes, build it"
