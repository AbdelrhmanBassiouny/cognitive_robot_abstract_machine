Plan
- Keep a nested pattern on an optional attribute from matching None.
Done
- is_type_filter_needed filters declared-optional single values; tests in test_match.py; draft PR #629 on main (bug, bug-fix).
Next
- Separate fixes: set[X] | None nested pattern raises TypeError; a(S)(xs=a(X)) matches an empty set.
