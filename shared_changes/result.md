# Result

No job got worse in any pair that can be compared. But no run was done, with the old code or the new, so the runs cannot
show that these jobs are safe. They show that the new grasps let the hand get further in three of them.

## Every user of the two changes

| user | changed by | can its behaviour change? |
| --- | --- | --- |
| food job onto the oven tray (physics) | both | yes, meant; counted before |
| sink to plate (`PickPlaceSinkToCounter`) | touch rule | only where "nothing touched" was raised after a touch; it filters no grasps by width |
| `PutIntoAFixtureFromAboveAction` | touch rule | the same; only its own tests use it |
| picking up an object in the other RoboCasa tasks, also food to oven without physics | width | yes: more grasps fit, and in physics the fingers close narrower |
| doors, drawers, racks, knobs, lids, taps | width | no: on seed 0 the same grasps fit as before. Width equal in 20 tasks, other in 10, where at most one grasp fits, before and now. In physics the toaster oven door would be closed on 45 mm instead of 63 mm, but only where pushing it shut fails |
| grasp learning in the kitchen (`kitchen_grasp_trials`) | width | yes: it closes to this width and uses it to tell whether the object fits. Trials recorded before and after are not the same experiment |
| coraplex: HSR milk, GARMI milk, Tracy boxes | width | no by reading: the grasp is square to the object or the object is a box |
| coraplex: Tracy shape sorting | width | no: measured, all four pieces equal |
| Stretch cereal (real robot) | width | only the watch on the hold, and only if the detected box is turned and its mesh is no exact box; its mesh is not here, so not measured |
| other coraplex plans in physics or on a real robot | width | closing and the watch on the hold, for objects that are no box and taken at an angle |

Plans that only move, without physics, do not use the width in coraplex.

## Runs (seed 0 unless named, Panda, physics, 20 runs)

| job | old | new |
| --- | --- | --- |
| counter to stand mixer | 1 grasp fits, never reached | 4 fit, hand closed on the food, then stopped |
| counter to toaster oven | 2 fit, never reached | 6 fit, hand closed on the food, then stopped |
| pack dessert | none fits | 6 fit, hand closed on the food, then stopped |
| counter to stove | none fits | 1 fits, never reached: pair not sure, see below |
| counter to drawer | none fits | 1 fits, never reached: pair not sure, see below |
| fridge shelf to drawer | 1 fits, never reached | 9 fit, never reached |
| sink to plate, seeds 0 and 1 | stopped at the sink | stopped at the sink |
| counter to sink | a can | a pear: not comparable |
| counter to cabinet (old only) | stopped, arm against the counter | |
| counter to microwave (old only) | closed on the food, then stopped | |

- "Then stopped" is the error "violated collision constraints" between the fingers and the food they just took. The old code
  gives the same error in counter to microwave, so the change did not bring it in. I did not look for its cause.
- The touch rule was never reached: both sink runs stopped before the plate. So for the sink job it is checked by reading
  only.
- Counter to sink: the same task and seed gave a can in one run and a pear in another. I do not know why; three later
  starts all gave the can. In the counts of the food job the food had the same size in every
  pair where both runs reached it, so they stand.
- Counter to stove and counter to drawer: the kind of food is the same in both runs (eggplant, ladle), but the grasps that
  fit do not agree with the widths I measured for these tasks. So it may be another eggplant or ladle, and these two pairs
  say nothing about the change. In the three jobs that got further, the grasps that fit before and now and the width the
  hand closed to do agree with the measured widths.
- The forecast was nothing worse, one or two jobs further, no job done. It was three jobs further; the rest held.

Not checked: the PR2, whose model is not installed here; other seeds; and, by running, toaster oven to counter and fridge
drawer to shelf, where the widths say that more grasps fit now. The widths were measured in 57 of 58 tasks; sink to counter
failed in the measuring script, but it filters no grasps by width.
