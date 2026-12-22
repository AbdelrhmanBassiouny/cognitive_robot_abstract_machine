# Can a robot follow its own failure into its own code?

A study on main at d2043a041. Files:

- `bar.md`: the bar for the commit count, committed before any commit was drawn
- `draw_commits.py`, `commits.csv`: the draw (seed 20261222) and every label or reason for skipping
- `switch_off.py`, `switch_off_results.jsonl`: scenarios with and without a hand-written transformation
- `repair_drive.py`, `repair_drive_results.jsonl`: every small change tried for the drive that stalls

## 1. The experiment

Simulation: `KinematicallySimulatedPlanExecutor`, in the apartment world of the tests. The executors
take their transformations as arguments, so each was left out by argument, not cut from the code.
Times are wall time on 4 cores, without loading the world.

| Scenario (Stretch) | Transformation left out | Result | Simulated / wall time |
|---|---|---|---|
| Drive 0.5 m | none | arrives | 4.5 s / 0.1 s |
| | `DriveWithTheDifferentialDrive` | "arrives" in one tick: `WriteTheOdometryInsteadOfCommandingAPose` puts the base there | 0.05 s / 0.002 s |
| | that and `WriteTheOdometryInsteadOfCommandingAPose` | **fails**: `MotionMadeNoProgress`, 22 cm short | 8.2 s / 0.2 s |
| Reach, arm facing away | none | **fails**, as its test demands | 9.7 s / 0.3 s |
| | `KeepStretchFromTurningWhileMovingItsTool` | **succeeds**, turning the base 84 degrees | 7.5 s / 0.6 s |
| Reach, 22 cm short | none | succeeds, base turns 0 degrees | 7.3 s / 0.2 s |
| | `KeepStretchFromTurningWhileMovingItsTool` | succeeds, base turns 33 degrees | 7.2 s / 0.2 s |
| | `MoveStretchToolCenterPointInAStraightLine` | succeeds | 7.3 s / 0.2 s |
| Close a drawer | none | closes to 9 mm | 110 s / 10 s |
| | `KeepStretchInFrontOfTheContainerItCloses` | closes to 10 mm | 108 s / 11 s |
| Fetch a spoon from a closed drawer | none | spoon on the table | 221 s / 38 s |
| | `OpenDrawerBeforeMoveAndPickUp` | **spoon on the table, drawer never opened** | 134 s / 17-22 s |
| The same, avoiding collisions | none | fails: the base touches the next cabinet | 28 s / 29 s |
| | `OpenDrawerBeforeMoveAndPickUp` | fails: the spoon touches the drawer | 82 s / 29 s |

Of five transformations, leaving one out made the default simulation report a failure in **none**.
One failure appeared once the simulator could no longer teleport the base.

In the last run the drawer slid 45 cm open although no step pulls it; the diagnosis names the
looking step as the last to move it. With collision avoidance on, Stretch stood 5 mm above the floor,
because its wheels are modelled 1 to 2 mm inside it and the run otherwise ends on the first tick.

### Following the failure by hand

1. The report: `BasePosition` stopped approaching its goal.
2. The diagnosis: `TaskStalled`, "one other node caused it": `BaseOrientation`, because both drive the
   yaw. Suggestion: repair that node. This is wrong. `find_causes_of_stall` returns a conflict without
   testing it; only its other branches retry the task. Dropping `BaseOrientation` reaches 0 of 6 goals.
3. What is left of the way: 22 cm, straight to the side of the base. *Fact needed: the direction of
   the remaining error, and the directions the base can move in (`DifferentialDrive`: forward and turn).*
4. Who asked for a sideways motion: `HolonomicBaseGoal`. *Fact needed: which line built this node.*
5. `NavigateAction.create_goal` builds it from the field `base_goal_type`. *Fact needed: where the value
   came from, and whether anyone chose it.*
6. Nobody did. It is the default in `DrivesBase` (`robot_plans/actions/core/navigation.py`, line 83).
   *Fact needed: the values the field may take, here the subclasses of `MobileBasePoseGoal`.*

### Which repair does simulation pick?

Nine changes, six goals each, judged by the pose reached
(5 cm, 0.05 rad), not by what the plan claims.

| Change | Stretch | Tiago | PR2 |
|---|---|---|---|
| none | 0 | 1 | 6 |
| `DifferentialDriveBaseGoal` (the human's fix) | **6** | **6** | **6** |
| `SetOdometry` (teleports, steps up to 2.8 m) | **6** | **6** | **6** |
| drop `BaseOrientation` (the diagnosis's advice) | 0 | 1 | 3 |
| position, then orientation | 1 | 1 | 6 |
| orientation, then position | 1 | 1 | 6 |
| position tolerance x 3 / x 30 | 0 / 0 | 1 / 0 | 6 / 2 |
| orientation tolerance x 3 / x 30 | 0 / 0 | 1 / 1 | 6 / 4 |

- One round over six goals costs about 1 to 2 s. All of them on one robot cost under 20 s.
- Two changes tie. The teleport is 13 times faster, so a tool that ranks by success and time picks the
  cheat. A limit on the base's step per tick (3 cm against 2.8 m) singles out the human's fix.
- With tolerance x 30 the plan claims 4 of 6 goals on Stretch and reaches none.
- The condition of the fix, "only for a differential drive", does not follow from success: the fix also
  reaches all six goals on PR2. It is only slower there (1.6 s against 0.9 s wall time).

## 2. Is the gap real?

2115 commits are in the frame; 98 were read to keep 40. One reader, from the diff alone; the old code was
not run, and knowing the fix makes a cause look easier to find than it was.

| Cause | Kept | Findable, small and checkable |
|---|---|---|
| controller | 16 | 5 |
| wrong logic | 12 | 7 |
| world model | 5 | 4 |
| constant or default | 3 | 1 |
| missing or misordered step | 3 | 0 |
| perception | 1 | 1 |
| test | 0 | 0 |
| **all** | **40** | **18 (45 %, 95 % interval 31 to 60 %)** |

The bar was 12, so the gap is real by the bar. But 7 of the 18 would crash with a traceback that already
points at or near the line. Ten (25 %, interval 14 to 40 %) are silent wrong values, the kind that needs
following; one is unclear. No small fix was a missing plan step, which is what plan transformations add.
"Test" is 0 partly by construction: commits that only repair tests are outside the frame or skipped.

## 3. The older work

*Read* means the text itself, at least the parts used here. *Summary* means only what other sources say.

| Work | Could do | Missed | Why it stopped | Same role here | Idea to take |
|---|---|---|---|---|---|
| Sussman, HACKER, 1973 (summary: Müller; Kazhoyan et al.) | debug its own blocks-world programs and keep the lesson | a real robot, concurrency | idealised world | none keeps lessons | store the general lesson, not the patch |
| McDermott, temporal logic, 1982 (summary, from general knowledge) | reason over many possible futures and facts that persist | link to running programs | a theory, not a system | `StateHistory`, `NodeRun` | "it stays true unless something changes it" as a checkable assumption |
| McDermott, RPL and XFRM, 1992 (summary: Müller, Beetz 2002) | improve reactive plans by projecting them | realistic world | grid world | cramph, `ActionTrial` | criticise a projected run, not the text |
| Beetz, concurrent reactive plans (read: 2002 overview; book: summary) | diagnose projected failures; failure models pick the rules | manipulation, new rules | rules by hand | `diagnosis_kinds`, `PlanTransformation` | index repairs by kind of failure |
| Hammond, CHEF, 1987 (read) | simulate, explain the failure causally, pick a repair by the explanation, foresee it next time | sensing, concurrency | complete rules of a cooking world | `FailureDiagnoser` | remember what predicts the failure |
| Simmons, GORDIUS, 1988 (read) | trace a bug to an assumption: an event happens, a value, an order, nothing else interferes | robot programs | costly; needs causal models | counterfactual retries | a short list of assumption kinds |
| Müller, TRANER, 2008 (read in part) | rewrite household plans, test in simulation, keep the better plan | default plans, rules and simulation by hand | simulated robot; effort of writing rules named as future work | `PlanRewriting` | syntactic and semantic conditions kept apart |
| Mösenlechner, CRAM, 2016 (read in part) | record execution traces, query them, project quickly | a full transformational planner, named as future work | not built | run graph, `ActionTrial` | ask questions of a trace |
| Kazhoyan et al., 1812.08226 (read) | three transformations on a real PR2 | "does not store the transformed task tree"; changing the code directly is "a more challenging task" for future work | - | `PlanTransformation` | - |

Recent work, all read in part:

- ASPIRE (arXiv 2607.00272, v2 October 2026): an agent writes robot programs, reads traces of every primitive,
  repairs the program, validates it in simulation and stores what worked as skills for other tasks and
  robots. Its limits: a fixed set of primitives, "future systems should study how agents can safely
  propose, validate, and incorporate new robot primitives", and skills checked only once, on admission.
- RoboDx (2611.23816, November 2026): 100 repair tasks with injected faults in navigation code. The
  strongest model's repair was verified on 98 of 100, yet on two-fault tasks only 17 of 49 verified
  repairs removed both. Shown the same measurements, four models named the cause on 27 to 38 of 94
  tasks; given the simulator's output for every hypothesis, on 89 to 94.
- Skeptic (2611.33560, November 2026): wrong diagnoses poison a skill library; logs of measured effects
  and stricter admission raise success by 15 and 12 points.
- SimEX (2609.38982) screens repairs in a corrected simulator. RHO (2606.16458) evolves repositories of
  several files. RoboRepair (2410.18893) writes a recovery program from the trace. Hammond, Biswas and
  Guha (1909.02778) infer the likely cause and recover, for sequential programs. RoboBugBench (summary,
  from RoboDx) has 33 real defects of a navigation stack, 24 to 36 % repaired.

**Has it been done?** The loop, yes: fail, read the trace, change the program, check in simulation, keep
the lesson. I found nobody who does it (a) below the fixed primitives of a large, existing manipulation
framework, (b) with a causal test of each suspected value, and (c) keeping the repair with a tested
condition for when it applies. That is an absence in a short search, not a proof.

## 4. Overlaps

**Changes with a condition.** `PlanTransformation` rewrites a running plan where `is_applicable` holds: it can read
the robot and the world, but has no declared effect and no undo. `KnowledgeAction` (branch
`knowledge-action-base`) declares `precondition` and `effects`, so an effect can be predicted and searched
over, but it only has a form for facts so far. Neither should absorb the other: a transformation as a
knowledge action would lose direct access to an expanded plan, a knowledge action as a transformation
would lose its declared effects. Share one thing: the condition, stated as a query, so that a repair of
code and a rewrite of a plan can say "differential drive" in the same words.

**Two diagnoses.** The run graph (`RunCausalGraph`) says *which run* caused the failure, from one run. `CausalCircuit.diagnose_failure`
says *which value* is unusual among many runs, and suggests a better range. They meet at the causal
relations an action declares: the graph names the action, the relations name its variables, the circuit
ranks them. Nothing in coraplex uses `CausalCircuit` yet. Both miss the same link: from a value to the
line that set it.

**Who.** From the history: nvasant wrote 19 of the 21 commits (merges left out) on `failure_diagnosis` and 43 of the 50 on
the causal circuit, and most of `cramph/causal_edges.py`. jonas Dech wrote most of `plan_transformation.py` and
`cramph/failure_handling.py`. Code owners: Tigul and sunava (coraplex), ichumuh and Tigul (cramph), tomsch420 (probabilistic
models). To agree first: who owns the step from a value to its source line; that a blamed conflict is
tested like the other causes; where a record of tested repairs lives.

## 5. Could ripple-down rules hold the repairs?

The idea: a failed case gets a repair as its conclusion, later exceptions refine it, and the old failed
cases are replayed as cornerstone cases. Checked by hand and with nine more runs; no rule engine was built.

**What the conditions look like.** Of the 21 concrete transformations in coraplex's source (three in demos
left out, all always applied; one reader):

- 5 always apply: `DetectBeforeGrasp`, `ParkArmsAroundPickAndPlaceSteps`, `WriteTheOdometryInsteadOfDriving`,
  `DetectWithRoboKudo`, `LetContactCarryTheBodies`. Their real condition is hidden in who adds them to
  an executor (physics, real robot, a trial).
- 10 have a plain condition: the Griplink, PR2, Robotiq and two Garmi gripper ones, `KeepTheTorsoUprightWhileUsingATool`,
  `DriveWithTheDifferentialDrive`, `KeepStretchInFrontOfTheContainerItCloses`,
  `WriteTheOdometryInsteadOfCommandingAPose`, `WatchThatTheGraspHoldsItsObject`.
- 6 are a rule with exceptions: `KeepStretchFromTurningWhileMovingItsTool`, `MoveStretchToolCenterPointInAStraightLine`,
  `CloseFingersToObjectWidth`, `OpenDrawerBeforePickUp`, `OpenDrawerBeforeMoveAndPickUp`, `ParkArmsBeforeFirstAction`.

**Which facts the conditions of the tried fixes read.**

| Fix | Reads | Known at the moment of failure? |
|---|---|---|
| differential drive | the type of the robot's drive | yes |
| keep Stretch from turning | robot type, whether the base moves with the arm, the actions above and below the node | yes |
| straight line | robot type, type of goal, owning action, root of the chain | yes |
| in front of the container | robot type | yes |
| open the drawer | which drawer holds the object, how far it is open | only as it is *now*: the run may have moved both |

The failed node is a task deep inside the action. `Action.enclosing_action_of` leads from one to the other.
The conditions are asked when a plan expands, before it runs, so a case must keep the world from before
the failed step. That a value is a default nobody chose is recorded nowhere.

**Is the condition needed?** Each fix applied without it, on plans that already ran:

| Fix, without | Plan | Result |
|---|---|---|
| its condition | drives on PR2 | no break, 6 of 6 |
| its condition: in front of the container | PR2 closes a drawer | no break, but the base turns 90 instead of 38 degrees |
| its condition: keep from turning | PR2: two reaches, closing a drawer | same results as before (PR2's base stands still while reaching, so a weak test) |
| **its container exception: keep from turning** | **Stretch closes a drawer** | **breaks: `EmptyUnderspecified`, the drawer stays 30 cm open** |

So "only this robot" was never needed for a plan to succeed. One exception inside a robot was.

**Worked example.** Cornerstone case 1: Stretch reaches for milk and swings its base. Rule: *Stretch moves its
tool: hold the heading.* Case 2: Stretch closes a drawer, and the rule makes it fail. Exception: *unless it
moves a container by its handle.* The human's `is_applicable` holds this very exception, two more
("unless the action drives the base", "unless something above holds it already"), and one more condition
(the base moves with the arm).

**Reading.** The form fits: about three in ten are already rules with exceptions, written as `and not`. Two
limits. Case 1 is no reported failure, so a person or a side-effect check has to raise it. And replaying
cornerstones by success alone would miss the drawer front, the teleport and the 90 degrees: each case must
keep its side-effect checks too.

## Corrections to the starting claims

1. Holds. The parts exist, but the circuit and the plan diagnosis are not connected.
2. Holds, and is too kind: in the one real failure here the diagnosis names a wrong node with confidence.
3. Holds, with both quotes checked.
4. Does not hold as stated. Most of these transformations do not answer a failure the simulator reports.
   One makes a plan fail on purpose. They encode what people want, so they are no ready answer key.

## Recommendation: change the plan

Do not build "a robot that repairs its own code": others are ahead. Study the two things this experiment
broke on: *what a simulation must check* before a repair may be believed, and *which condition* a kept
repair needs. First step: 20 cases in this framework, 10 silent bugs from `commits.csv` and 10 robot
ports, each with a check of side effects (steps too large, bodies passing through each other, things
moving that nobody moves). Compare a coding agent given the trace with the same agent given causal tests.

- Go further if the causal tests find the right line in at least 5 more of the 20 cases.
- Stop if the plain agent does as well, or if side effects have to be written by hand for every case.

## Not checked

- Physics simulation and a real robot. Only the drive, the reach and closing a drawer ran on more than one robot.
- The repository's own tests were not run: they need generated ORM files. The scenarios were rebuilt from them.
- Four ROS message packages that a kinematic run never uses were replaced by empty stand-ins.
- HACKER, RR-941, the 1982 paper and Beetz's book could not be opened; only their descriptions were read.
- Nobody else labelled the commits. Open pull requests upstream were not read.

## Running it

Python 3.12 from `uv sync --extra dev`, ROS 2 Jazzy's `rclpy` and message packages, and the model packages listed in
`.github/docker/setup_workspace.py` on `AMENT_PREFIX_PATH`. From the repository's root, with it on `PYTHONPATH`:

    python experiments/self_repair_study/switch_off.py fetch_spoon stretch OpenDrawerBeforeMoveAndPickUp
    python experiments/self_repair_study/switch_off.py close_drawer stretch --without-container-exception
    python experiments/self_repair_study/repair_drive.py stretch
    python experiments/self_repair_study/draw_commits.py d2043a041 20261222

The first run splits the collision meshes, which takes several minutes and is cached.
