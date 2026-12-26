# RoboCasa road: standing rules

- The goal is to find hard research problems and the limits of what we can do. A failure with a known cause is a result; a higher number without one is not.
- Dates are proposals of the planning session. The owner may move any of them.
- Every measure (jobs, seeds, success rule, damage limits, what counts as a failure) is written down and pushed before the first counted run. Nothing is tuned on counted runs, and every run counts once.
- Success is RoboCasa's own check. Damage is recorded beside it, never mixed into it.
- Work comes as small draft pull requests of about 400 changed lines or fewer, one subject each, with tests. They target the branch robocasa-road/base, which stays at commit 5c788b1e00 of the public branch robocasa-experiments. Only the owner merges.
- Every result says what the simulation tells the robot and what it would have to see for itself in a real kitchen.
- Neighbour plan: eql-planning-robots. Its items robocasa-goals, robocasa-slice and iros-experiments (goals read from success checks, planned tasks, the IROS experiments) stay there and are not repeated here.
- Colleagues' forks and the upstream repository are read only.
