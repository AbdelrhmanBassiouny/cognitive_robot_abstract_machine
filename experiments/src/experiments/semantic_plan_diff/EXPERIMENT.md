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
