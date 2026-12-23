# Can a program say what changed in meaning between two robot plans?

This experiment lives on the branch `experiment/semantic-plan-diff` and is not meant to
be merged. Everything up to "Result" was written and committed before any code of the
experiment.

## The problem, and who has it

**Who:** whoever reviews a change to a plan, or runs a demo on a robot after somebody
else changed it, and has to answer one question: *will the robot do something else than
before, and what?*

**Why the tools at hand do not answer it:** `git diff` answers "which lines changed".
Since 1 October 2026, 45 commits touched the `demo.py` files under `coraplex/demos`.
Most of them rename, reformat or turn positional arguments into keyword arguments. Two
of them show the two ways a text diff fails:

- `203c33f2e8` ("Spell out the dimension of the spatial-math names") changes 52 lines in
  six demos (36 removed). The plans mean exactly what they meant before. A reader has to
  look at all 88 lines to find that out.
- `a1713c267c` ("Give the arm to the places in the demos and examples") changes 43 lines
  in five demos. In four of them, one fact changed: the place is told its arm. In the
  GARMI demo, the same diff also moves steps into a list `laying_down`, which means
  nothing, and turns `a(PlaceAction)(...)` into `PlaceAction(...)`, which means that the
  place no longer waits until it starts to be decided. The one line that matters looks
  like all the others.

The same question comes up for two *runs* of one plan. A plan may leave its grasp open
(`a(PickUpAction)(grasp_candidate=<any grasp of the milk, closest first>, arm=arm)`), so
the same source can take the milk from the left in one run and from the front in the
next. Here a text diff is empty although the robot did something else.

A concrete example, from the plan of `coraplex/demos/coraplex_hsr_mujoco_demo/demo.py`:

```python
Sequence(nodes=[
    MoveTorsoAction(torso_state=TorsoState.HIGH),
    ParkArmsAction(arms=hsrb.all_arms),
    NavigateAction(planar_goal_pose=taking_pose),
    PickUpAction(grasp_candidate=..., arm=arm),
    NavigateAction(planar_goal_pose=...),
    PlaceAction(arm=arm, graspable=milk, goal_pose=target),
    ParkArmsAction(arms=hsrb.all_arms),
])
```

Inserting one `ParkArmsAction` after the pick-up should be reported as "the arms are now
also parked after the milk was picked up", not as four different steps from position five
on, which is what comparing step by step gives.

## Hypothesis

A coraplex plan is already a tree of typed objects, and the repository already knows how
to expand it into the motions it consists of (`Statechart.add_node`), which parameters a
step was given (`Action.designator_parameter`), and what each motion moves and reads in
the world (`StatechartNode.compute_world_access`). So:

> A small program on top of these can report the difference between two plans as a short
> list of statements about what the robot does differently, is silent when only the way
> the plan is written changed, and does both clearly better than a text diff of the
> source and than a field-by-field comparison of the plan objects.

## What is measured

The cases are pairs of plans: a plan taken from a demo of this repository, and the same
plan after one realistic edit to its source. Their intended meaning is written down as
data (kind of change, kind of step, parameter, words the statement has to contain)
before the program is run on them. At least 20 cases are used while building. Another 10
are set aside: written at the same time, committed before the first run, and run once at
the end.

**A report has the right meaning** if every change the case names is stated, and nothing
else is stated. For a case with no change in meaning, the report has to be empty.

| | Success | Refuted |
|---|---|---|
| Right reports, cases used while building | at least 90 % | |
| Right reports, cases set aside | at least 80 % | below 60 % |
| Lead over the field-by-field comparison, over all cases | at least 25 percentage points | below 10 percentage points |
| A changed behaviour reported as "no change" | never | in any case set aside |
| Words in the report against words in the changed lines of the text diff, median over the cases that change the meaning | at most half | more than the text diff |
| Time for one comparison, the world being there already | at most 1 second | more than 10 seconds |

Anything between the two columns counts as "holds in part".

**The baselines**, each read as generously as is defensible:

1. *Text diff of the source* (`difflib`, no context lines). It cannot state a meaning, so
   it only competes on two things: being empty when the meaning did not change, and
   length.
2. *Field-by-field comparison* of the two plan objects: the steps at the same position
   are compared parameter by parameter, down to nested steps, with the same notion of
   equal values as the program under test (poses by their numbers, bodies by identity).
   Its output is scored by the same rule, with one allowance: stating the same change
   several times is not counted against it.
3. *Text diff of a printout* of the plan objects, one line per parameter. This is the
   cheapest thing that could work, and it already ignores variable names and formatting.
   Like the first one, it is only scored on being empty and on length.

For two runs of one plan there are only a few cases, to see whether the idea carries
over. They have no success threshold.

## What would refute the hypothesis

Any entry of the last column above. In particular, if the field-by-field comparison is
about as good, the effort is not worth it, and if one real change among the cases set
aside is reported as "no change", nobody can rely on the silence, which is half of the
value.

## What was checked before this was written

Only what can run at all without ROS: the PR2 can be built from the MJCF file in
`semantic_digital_twin/resources/mjcf` after adding five links that its collision
configuration names and simple boxes for its finger tips, and plans of coraplex actions
expand, compile and even run in it. No comparison had been written.

## The cases

Written and committed before any comparison was written: `plans/` holds five plans taken
from demos and tests, retold for one PR2 in front of a milk carton and a bowl, `changes/`
one patch for each edit, and `cases.py` what each edit means. 24 cases are used while
building (5 without a change in meaning) and 12 are set aside (5 without a change in
meaning).

## Result

**In short:** the part about meaning held on every measure, the part about length did
not. By the rule written above, where any entry of the last column refutes, the
hypothesis as a whole is refuted; what remains is a report that is right and silent when
it should be, but not shorter than the text diff of a small edit.

| | Asked for | Measured | |
|---|---|---|---|
| Right reports, cases used while building | at least 90 % | 24 of 24; 21 of 24 on the first run | held |
| Right reports, cases set aside | at least 80 % | 12 of 12, run once | held |
| Lead over field by field, all 36 cases | at least 25 points | 100 % against 64 % (23 of 36), 36 points; 25 points on the cases set aside | held |
| Changed behaviour reported as "no change" | never | never in the final version, once in the first run | held |
| Words of the report for each word in the changed lines of the source, median | at most 0.5 | 2.6 while building, 1.2 set aside | refuted |
| Seconds for one comparison | at most 1 | median 0.35 to 0.7, most 0.9 to 1.5, on a machine busy with other work | in part |

The other baselines, on the 10 edits without a change in meaning: the text diff of the
source is never empty, the text diff of a printout is empty for 7, field by field for 7,
the comparison under test for all 10.

Reproduce it with `python -m experiments.semantic_plan_diff.evaluation building` and
`... set_aside`. For example:

```text
step added: park arms (left arm, right arm), after pick up milk
move torso now after park arms, navigate: the order makes no difference
arm of pick up milk, place milk: left arm instead of right arm
target pose of navigate; look target of face at, look at; goal pose of place milk: z 0.95 instead of 0.8
```

### What was changed after seeing scores

Three corrections after the first run on the cases used while building: an open choice
was taken to equal any arm (see below), a grasp was compared by its pose alone and so
never said "from above", and the name of a parameter of a query was lost. Nothing was
changed after the cases set aside were run, and no expected meaning was changed at all.

### Two checks nobody chose the edits for

These were added after the scores and had no threshold.

- `silence_check.py` changes every number, switch and unset value of the first action of
  each kind in the plans, one at a time: 23 changes, 21 reported. The two silent
  ones are `PickUpAction.grasp_detection_threshold`, which no code reads although its
  documentation says what it decides, and `PickUpAction.object_friction`, which is
  documented as applied by the caller and not by the action. The first silence is right
  and pointed to a bug; the second would hide a real change from whoever applies it.
- Two runs of one plan that leaves its grasp open, with the robot standing elsewhere: 4
  of 4 right (two runs that decide alike, two that take the milk from another side). The
  text diff of the source is empty for all of them.

### What surprised

- **Field by field is a good baseline as long as nobody adds, removes or moves a step.**
  It got 21 of the 23 cases right whose steps stay where they are, and 2 of the 13 that
  edit the steps, with reports of up to 150 words. So the value lies in matching
  steps, not in knowing about robots.
- **A text diff of a small edit is short.** `arm = robot.left_arm` is one line. The report
  is longer because it says what the diff leaves to the reader: which steps the arm
  reaches. It is shorter only where the edit is spread out (43 words against 9 for a
  changed torso height hidden among renamed variables).
- **Expanding the plan decides what is "the same", up to what is set when a step starts.**
  A written-out default, arms listed in another order and an unread parameter all vanish
  once both plans are expanded into motions. But `PlaceAction` fills in its goals in
  `on_start`; two places with different retreat distances are expanded into equal
  looking motions. The comparison has to count a goal that is not known yet as different.
- **Equality is not safe next to queries.** `arm == variable(Arm, ...)` builds a condition,
  which counts as true. That is how the one changed behaviour was missed in the first run.
- **The verbalizer cannot say what changed.** It renders the arm, the grasp and the pose of
  a query as "a specific PR2RightArm", so a query before and after most changes reads the
  same. Values needed a wording of their own; only the conditions use the verbalizer.

### What a real feature would need

- The step matching and the expansion rule, which are about 1250 lines here with their
  documentation, and a way to build a plan without starting its demo: the demos cannot
  be imported without ROS and meshes, which is why the plans had to be retold.
- One place on each kind of value that says what makes two of them equal and what names
  them, which the verbalizer could then use too.
- For the reader of a pull request, the report next to the text diff rather than in its
  place: it answers "does the robot do something else", and the diff "where was it
  written".
- For runs, the outcome of the steps. This compares what was decided, not what happened.

### Limits

- One author wrote the plans' retelling, the edits, their meanings and the program. The
  cases set aside were known to that author while the program was written, so 12 of 12
  says that the program does what it was meant to, not that it will do so for edits
  somebody else thinks of. 36 cases in five plans for one robot are few.
- "Right" is judged by the kind of change, the step, the parameter and a few required
  words, not by a person reading the report. Nobody was asked whether it helps.
- That two steps are independent is read from the degrees of freedom and frames they
  move and read. Collisions on the way are not considered.
- Differences below 0.5 mm or 0.002 rad count as none, by a tolerance chosen by hand.
- A step whose place in the plan and value both change is matched by the fewest
  differing values, which was never tested where that is ambiguous.

### Bugs met on the way

None of them was fixed here.

1. `PickUpAction.grasp_detection_threshold` does nothing. It is documented as the share of
   rays that has to hit the object for it to count as held, and handed on to
   `GraspingAction` and `ReachAction`, but no code reads it:
   `grep -rn grasp_detection_threshold coraplex/src giskardpy/src`.
2. A joint state cannot be hashed, although it defines `__hash__`, because that hashes two
   lists:

   ```python
   from semantic_digital_twin.datastructures.joint_state import JointState
   hash(JointState())  # TypeError: unhashable type: 'list'
   ```

3. A world cannot be printed before its collision detector was compiled. A context cannot
   be printed before it has its `tick_variable` either, which breaks printing any plan
   that searches for a standing pose:

   ```python
   from semantic_digital_twin.world import World
   repr(World())  # AttributeError: ... no attribute 'compiled_collision_fks'
   ```

4. The verbalizer names one object ("a specific Wheel") but prints the `repr` of objects in
   a list, which for `a(ParkArmsAction)(arms=[robot.right_arm])` is a sentence of 137626
   characters:

   ```python
   verbalize_expression(a(Car)(wheel=Wheel(size=1), wheels=[Wheel(size=1)]))
   # Generate a Car given that its wheel is a specific Wheel, and its wheels is [Wheel(size=1)]
   ```
