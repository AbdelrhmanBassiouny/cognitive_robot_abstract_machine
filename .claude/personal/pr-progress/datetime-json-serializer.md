## datetime-json-serializer (cram2#1095) — DatetimeJSONSerializer, resolved 2026-12-04

`/plan-item-resolve datetime-json-serializer`, auto mode. Untracked: no plan item, no fork
pull request; the upstream pull request cram2#1095 is opened from this branch.

### What was wrong

At head `d8eacd61a`, #1095 had two approvals (tomsch420, LucaKro), no review threads, and one
red check: `test_each_lib (probabilistic_model, ...)`. That failure came from main at the
time, not from this change: cram2#1094 (the 26.11.0 release, no datetime change) failed the
same job, and `probabilistic_model` never touches `datetime`. cram2#1096 later moved it into
the krrood family (`test/krrood_probabilistic_models_test`), and its run passed.

### Done

- Merge probe against cram2 main `16e0ab626`: CLEAN. Merged it locally as `e91121549`;
  the diff against main is still the two intended files.
- On that merge, Python 3.12: serializer + ORMatic field-storage and type-mapping tests
  184 passed; `test/krrood_probabilistic_models_test` 2180 passed, 198 skipped, 1 xfailed.
  Not run: its 5 torch files (torch unreachable from the session).
- Pushed `e91121549` to the fork branch (user agreed), so #1095's CI reruns on it.

### Next

- Read #1095's new CI run and whether both approvals survived the push; nothing else
  owed by this session.
