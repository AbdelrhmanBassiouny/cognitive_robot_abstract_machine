## Plan
- Nested `inference` arguments; `changed_state` aggregator; `Fact.ground_terms()`
- `State.apply_effects`/`apply_action` classmethod queries; simultaneous changes; inapplicable yields nothing
- Aggregate effect values grouped by term operands; call collection args compared by content

## Done
- All implemented and pushed; kickoff review findings fixed or answered (in PR description)
- Local: planning + EQL 1794 passed, doctests, krrood format/check

## Next
- Read CI on #625 when it reports
- Owner: discuss the api-break with krrood code owners before review
