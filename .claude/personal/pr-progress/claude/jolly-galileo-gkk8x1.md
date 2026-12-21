**Plan**
- EQL-bodied counted predicate in the counted_calls mimics
- Pin: one query in two States calls the predicate once per State
- Pin: a nested query with another state= never reuses the outer calls

**Done**
- Bootstrap, draft PR 634, both tests written and pushed (mutation-checked)
- Code review (medium): two nits, no change needed

**Next**
- Owner review of the draft PR
