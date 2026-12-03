# terminological-knowledge-actions - standing rules

- The research behind this plan: https://claude.ai/artifact/SXJhhpkiSASKcTDcgx6ksU (summary) and https://github.com/KAOS-repositories/basstler/tree/claude/personal-notes/.claude/personal/research/design-review (its sources). Its basstler counterparts are the knowledge-actions, design-review and invariants plans on KAOS-repositories/basstler.
- An assertive knowledge action (ABox) changes facts about instances; a terminological knowledge action (TBox) changes classes, fields, bases, members and generic bindings. Both are a KnowledgeAction: parameters, a precondition and effects.
- A terminological action changes a class model held as a State. Editing source files is basstler's job, through recipes that mirror these actions.
- krrood imports no other workspace package; its tests mimic the classes they need in test/krrood_test/dataset.
- Every rule of eql-planning holds here.
- Making the knowledge level explicit is what makes code deterministic for tools: a class model held as a State can be queried, so where a terminological action applies, and what a change did, are answers to queries rather than guesses.
