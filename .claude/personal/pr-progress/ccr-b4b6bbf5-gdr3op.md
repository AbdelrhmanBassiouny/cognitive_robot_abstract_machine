# krrood-classproperty-fix (PR #628)

## Plan
- Failing-first tests: an inherited abstract classproperty keeps its subclass abstract; an abstract classproperty read on its class carries the accessor's docstring.
- Fix `krrood.patterns.classproperty.classproperty`: answer with the descriptor while the accessor is abstract; carry the accessor's docstring.
- Run the krrood test packages, then the packages declaring abstract classproperties, for classes the fix newly makes abstract.

## Done
- Branch bootstrapped from main b48f5d6, draft PR #628 labelled bug-fix, plan item recorded in progress.

## Next
- Tests first, then the fix.
