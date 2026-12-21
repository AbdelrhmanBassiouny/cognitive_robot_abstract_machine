**Plan**
- Add an EQL-bodied counted predicate to the counted_calls mimics
- Pin: one query in two States calls the predicate once per State
- Pin: a nested query with another state= never reuses the outer calls

**Done**
- Bootstrap, draft PR 634

**Next**
- Write the tests, run test_call_results.py, push
