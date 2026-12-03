# agent-reflection - standing rules

- The research behind this plan: https://github.com/KAOS-repositories/basstler/tree/claude/personal-notes/.claude/personal/research/design-review. Counterparts: terminological-knowledge-actions and rdr-explanation here; design-review, knowledge-actions, invariants, authoring-profile and rule-enforcement in KAOS-repositories/basstler.
- An agent's explanation of a decision comes from recorded provenance, never from a story written after the decision.
- Every decision traces to the rule that made it, the assumptions its condition read and the code that states them, all as queries.
- A change to the decision process is a knowledge action with precondition and effects, recorded with the decision that prompted it and reversible.
- A self-change keeps the decisions on recorded cases unless it declares which it changes and why.
- krrood imports no other workspace package; tests mimic the agent classes they need in test/krrood_test/dataset.
