# PR #748 (draft, based on `main`)

**Plan**
- Let each side of `or_` hold on its own when a variable of the other has no value.

**Done**
- Fix and tests; `test/krrood_test` was run in full before the one existing test about this was changed with the user's approval, and `test_core` and `test_eql_rdr` after it.

**Next**
- Review by the user. With #745 it conflicts in `core_logical_operators.py`; `test/eql-joined-drafts` holds the resolution (`_results_of_right_operand_`).
