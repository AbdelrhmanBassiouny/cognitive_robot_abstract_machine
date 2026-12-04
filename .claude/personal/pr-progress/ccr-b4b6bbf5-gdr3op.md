# krrood-classproperty-fix (PR #628)

## Plan
- Fix `classproperty` so an inherited abstract classproperty stays abstract and carries its docstring, with failing-first tests.

## Done
- Tests failed first, then passed; fix committed (0062aa02a) and pushed; pre-commit hooks pass.
- krrood: only ConnectiveSourceEmitter and FillerRestriction become abstract, both intended ABCs.
- Other packages (read statically): no concrete class loses its value; affected test dirs match the base.

## Next
- Review of the draft, then promotion to cram2 via stacked-PR maintenance.
- Once a krrood-core release carries it, the plan's classproperty-from-krrood item can start.
