# Bar for the commit count, written before any commit was drawn

- Frame: non-merge commits on main at d2043a041 whose subject holds fix, fixes, fixed or bug,
  and which change a Python source file (not only tests, documentation or build files) under a
  path of coraplex/pycram, giskardpy, cramph or semantic_digital_twin/semantic_world.
- Draw: the frame is sorted by hash and shuffled with seed 20261222. Commits are read in that
  order; one that is not about failing robot behaviour is skipped and its reason recorded,
  until 40 are kept.
- Each kept commit gets one cause: constant, step, logic, world model, perception, controller, test.
- "Findable": following the failing value or node backwards reaches the changed lines.
- "Small and checkable": at most 20 changed source lines in at most 2 files, and a simulation
  without a real robot would show the failure and its absence.
- Both hold in 12 of 40 or more (30 %): the gap is real. 8 to 11: change the plan. Under 8: stop.
