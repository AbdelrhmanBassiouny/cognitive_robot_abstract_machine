# shared-verbalization - standing rules

- Splitting the core changes no wording: the golden strings of test_eql/test_verbalization are the
  check, and a failing one means the step was not a pure move.
- The pipeline keeps the phases of the generation literature it cites (Reiter and Dale; Gatt and
  Reiter, SimpleNLG): pre-scan, fold into fragments, discourse model, coreference, determiners,
  morphology, orthography, rendering. A front end supplies the pre-scan and the rules; everything
  after the fold is shared.
- The core depends on krrood-core, inflect and lemminflect only; it never imports a front end.
- The Python front end reads syntax without running the code, so it depends on no project it words.
- Converting Python to EQL, or EQL to Python, is not in this plan: EQL expressions are built from
  live classes, and the chart reads code without running it.
- Text is built by rules only. A construct without a rule is reported as unnamed and counted,
  never worded by free generation.
- The coupling inventory and the reasons are in flow_review, docs/plans/shared-verbalization.md.
