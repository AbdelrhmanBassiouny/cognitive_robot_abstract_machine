# cramph-eql-semantics: roadmap

- Analysis and design: https://claude.ai/artifact/Vv5dxWpA1gXJ2GFEGT8mMp (written on cram2#1074, closed without a merge; items build on main).
- eql-planning's planning core comes first; items here start after it.
- EQL gives the meaning; ticks run compiled code or re-evaluate on change, never interpreted EQL on every tick.
- On the real executor's ticks EQL only reads through a state, never puts the world into one; a predicted State for monitoring is built on a frozen base.
- A variable's value reaches a statement from the statements around it in the plan, never from a scan of the whole statechart.
- cramph imports only krrood and semantic_digital_twin; krrood imports no cramph.
