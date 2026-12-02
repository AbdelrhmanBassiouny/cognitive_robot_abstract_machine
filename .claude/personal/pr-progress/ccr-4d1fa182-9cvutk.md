## Plan
- EQL: `inference` evaluates expressions nested in tuple/list/dict arguments
- EQL: domain-agnostic aggregator folding change values onto the evaluation's state
- Planning: effect bindings become `StateChange`s in the query; `Fact.ground_terms()`
- Planning: `apply_effects`/`apply_action` return the joined query; aggregate effect values grouped by term operands

## Done
- Bootstrap: branch on fork `main` (#617 merged), draft PR #625, item recorded in progress
- Probed EQL: subquery aggregates, outer `where` over an aggregate subquery, `concatenation` of subqueries all work; nested tuple/dict args do not

## Next
- Ask owner: effects of one action simultaneous vs later-wins; where non-applicability raises; classmethods
- Tests first for step 1
