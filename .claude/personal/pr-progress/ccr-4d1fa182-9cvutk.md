## Plan
- EQL: `inference` evaluates expressions nested in tuple/list/dict arguments
- EQL: domain-agnostic aggregator folding simultaneous changes onto the evaluation's state
- Planning: effect bindings become `StateChange`s in the query; `Fact.ground_terms()`
- Planning: `State.apply_effects`/`apply_action` classmethods return the joined query; inapplicable yields nothing; both not-applicable exceptions removed
- Planning: aggregate effect values grouped by the term's operands

## Done
- Draft PR #625; fork main fast-forwarded and merged in; design decided with owner (in PR description)
- basstler visibility fix: KAOS-repositories/basstler#358 (draft)

## Next
- Tests first for nested `inference` arguments (test_eql), then implement
