# A query backend that finds plans: design and prototype

**Result.** It works and fits the existing backends unchanged. Its answers match an independent search on all 720 random problems. Breadth-first search is enough for tests and for kitchen tasks of about 6 steps; at 9 steps with 10 objects it takes over a minute. Compiled search is still not needed earlier than planned: going first to states with fewer unmet goal conditions cuts the largest kitchen task from 546,360 state changes to 1,074.

The prototype builds on #625, which is not merged. It is not meant to be merged either.

## Classes

```python
backend = PlanningBackend(action_types=(Drive, PickUp, PutDown))
plan = a(Plan).where(literal(cup).place == shelf).first(backend=backend, state=start)
plan.steps  # (PickUp(...), Drive(...), PutDown(...))
```

- **The goal is the `where` of a pattern of `Plan`**, read in the state the plan ends in. `for_all`, `exists` and numbers work.
- **`PlanningBackend` is a `GenerativeBackend`** that fills in the one open field, `steps`. So `limit`, `first`, `state=` and the wording "Generate a Plan …" work as they are, and it has the interface cramph's statements call. I did not run it in cramph.
- **Plans come lazily, shortest first**, one for each state that satisfies the goal.
- **Each state is expanded** with `applicable_actions()` and `State.apply_action(...)`.

## Check against plain Python

`reference_search.py` searches the same problems without krrood. I compared the number of reachable states and the shortest plan length to *every* goal state, and replayed each plan in plain Python.

| Domain | Agree | Unsolvable |
| --- | --- | --- |
| Blocks world of the tests, `clear` stored | 240 of 240 | 80 |
| The same problems, `clear` derived by an EQL condition | 240 of 240 | 80 |
| Robot carrying boxes up to a load limit (numeric effect) | 240 of 240 | 73 |

The problems have at most 73 states and 11 steps. A first run of 20 per domain had 4 differences, all with an `exists` goal, caused by a fault in `evaluate_condition` (below) that the backend now avoids.

## Time

A state change costs 5 to 10 ms when queries are built anew, and 1.2 to 5 ms when each action's query is built once (`reuses_queries=True`).

| Problem | Steps | States | New queries | Reused queries |
| --- | --- | --- | --- | --- |
| Turn over a tower of 6 blocks | 6 | 565 | 12 s\* | 2.7 s |
| … 7 blocks | 7 | 2,745 | **61 s** | 13 s\* |
| … 8 blocks | 8 | 14,490 | 372 s\* | **80 s** |
| Kitchen: 10 objects in 4 places, move 2 | 6 | 1,341 | 15 s\* | 3.8 s |
| Kitchen: 10 objects, move 3 | 9 | 20,864 | 303 s\* | **73 s** |
| Kitchen: 15 objects, move 3 | 9 | 83,648 | 1,108 s\* | 281 s\* |

\* Estimated from an 8-second sample; the four cases I ran to the end were within 10% of their estimates.

- **Where it goes:** with new queries, mostly into building them (46 to 73%). With reused ones, about 70% into applying actions, 25% into finding them, and under 10% into comparing states and checking the goal. A derived `clear` roughly doubles the time.
- **For a kitchen, steps matter more than objects.** With two closed places to open, moving 3 of 15 objects takes 11 steps and 546,360 state changes, about 14 minutes with reused queries. Real tasks have more actions.
- **Guided search**, counted in plain Python only, ranks states by steps plus five for each unmet goal condition. It needs 255 state changes instead of 51,182 for 10 objects, move 3. Its plans were equally short here, but that is not guaranteed, and a goal that is one `for_all` gains nothing.

## Alternatives

1. **Ground once and search over tables** (the planned compiled search). The plain Python search takes about 2 µs per state change, which bounds the gain. Cost: every condition and effect needs a translation; Python bodies and created objects need a way around it.
2. **Use an existing planner** (the planned `unified-planning-backend`). It has strong heuristics. Cost: a new dependency, the same translation, and goals limited to what its language can say.

I recommend this design with reused queries, then guided search, then compiled search as planned.

## Wrong or missing in #625 for this use

- **Equal situations are not equal states.** Moving a block away and back does not give the start state, because `State` compares what was assigned. The backend compares the values that differ from the live objects.
- **States that assign the same ground terms share one hash.** A set of 2,000 takes 1.6 s instead of 0.02 s.
- **Values are compared with `==`.** Resting on either of two equal blocks is one state, so a search would drop one. The backend still has this gap for hashable objects.
- **Created objects are always new**, so a search that creates objects ends only with `maximum_plan_length`.
- **The precondition is checked twice**, when finding an action and when applying it. The second check is about half of applying. A query for "each applicable action with the state it makes" is missing.
- **Parameters range over all live objects of their type**, also those of another world.

## Faults met

- **New: `evaluate_condition` is `False` for a true condition that is only a quantifier**, such as `exists(n, n == 2)` over 1 and 2. It reads the empty bindings of the result as false. `test/eql-joined-drafts` has it too.
- **Known: a precondition with a variable of its own gives an action once per match** (`plain-where-locals-existential`). This only costs time.
- **Outside EQL:** `krrood-planning` installed alone cannot create a `Symbol`, because `krrood-core` imports `krrood.ontomatic` without depending on it.

## Questions for the owner

1. **Is `a(Plan).where(goal)` the right goal query?** I recommend it. If any query could be the goal, a query for blocks would return plans.
2. **What should `EvaluatesUnderBindings` be?** It is not on `main`, #625 or the joined drafts, nor in any pull request text of the fork. If it means "a plan for each box", which is refused today, I recommend a later pull request.
3. **Should states be equal when all values are?** I recommend yes, comparing objects by identity, before the search is built.
4. **May guided search come before compiled search?** I recommend yes, as an option, with breadth-first as the default because it guarantees the shortest plan.
5. **Is one plan for each goal state enough?** I recommend yes; other plans to it are mostly reorderings.
6. **How is a search limited to one world's objects?** I recommend that `applicable_actions` takes the objects to range over.

## Pull requests

1. `evaluate_condition` for quantifiers, on `main`: about 40 lines.
2. Equality and hash of `State` by value: about 200.
3. `Plan` and `PlanningBackend` with reused queries, tested on the blocks world: about 400. It must also answer or refuse a condition on `plan.steps`, which silently finds nothing here.
4. The box-carrying domain, a short comparison as a test, and the user guide: about 400.
5. Guided search: about 250.

## Running it

From the repository root, with krrood installed and `PYTHONPATH=.:experiments`, run `python -m plan_search.` followed by `compare_with_reference` (45 s), `measure --seconds 8` (about a minute) or `state_faults`.
