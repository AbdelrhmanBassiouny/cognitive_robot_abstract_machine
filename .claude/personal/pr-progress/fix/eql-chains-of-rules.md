# PR #745 (draft, based on `fix/eql-selection-of-branches`)

**Plan**
- Evaluate a list of rules without nesting.

**Done**
- Fix, tests and full run of `test/krrood_test`; the results are in the pull request.

**Next**
- Review by the user. When the `or_` change (`fix/eql-sides-of-a-disjunction`) meets this branch, `OR._results_without_left_results_` has to evaluate the right side.
