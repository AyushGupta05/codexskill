# Scoring Rubric

Score each candidate against the user's normalized request.

## Weighted Buckets

- Intent overlap: `0-5`
- Feature overlap: `0-5`
- Maintenance/freshness: `0-4`
- Adoption/credibility: `0-3`
- Docs/onboarding quality: `0-2`
- License fit: `0-3`
- Adaptability: `0-3`

Maximum score: `25`

## Guidance

### Intent overlap

- `5`: near-direct match to the product idea
- `3`: adjacent workflow or strong partial overlap
- `1`: weak category similarity

### Feature overlap

- `5`: covers most core features
- `3`: covers a meaningful subset
- `1`: only one notable feature match

### Maintenance/freshness

- `4`: active recently and not archived
- `2`: somewhat stale but still viable
- `0`: archived or effectively abandoned

### Adoption/credibility

- `3`: clearly used or trusted
- `2`: moderate traction
- `1`: limited signal

### Docs/onboarding quality

- `2`: clear README or docs
- `1`: minimal but usable
- `0`: poor onboarding signal

### License fit

- `3`: clearly compatible with likely reuse
- `1`: unknown or restrictive enough to require caution
- `0`: bad fit for likely reuse constraints

### Adaptability

- `3`: easy to fork or compose around
- `2`: workable with effort
- `0`: brittle, closed-off, or poorly structured

## Derived Heuristics

- `strong_candidate`: total score `>= 18`
- `medium_candidate`: total score `13-17`
- `weak_candidate`: total score `<= 12`

Use multiple strong candidates as a crowding signal. Use one strong candidate with good license and adaptability as a reuse signal.
