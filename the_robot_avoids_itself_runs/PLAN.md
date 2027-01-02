# The robot avoids itself: plan and forecast

Written and pushed before any run with the new rule. Before it only the old code was run, to find jobs that it does complete.

**The change.** Branch `robocasa-road/the-robot-avoids-itself`. The planner keeps the Panda's own parts 3 cm from each other, as it does for most robots here, and stops a movement in which they touch. Parts on the two sides of one joint may touch, because RoboCasa's own physics never checks them either, and so may the fingers.

**Old and new.** Old is this branch: `experiment/one-plan-for-door-and-rack` with #779, #781 and #783. New is old and the change.

## 1. Not worse

| Jobs | Runs | Forecast |
| --- | --- | --- |
| Old kitchen, whole oven job, seeds 300, 302, 303 | new; old is known: all done | all three done: 75 % |
| Kitchen G, seed 406, whole oven job | new; old is known | same jobs done as before: 75 % |
| Other RoboCasa tasks in physics, seed 0, that the old code completes, at least 6 | old and new | none done before fails twice: 70 % |

A job that was done and fails is run a second time. If it fails twice, I stop and report, without tuning.

## 2. Better

The repository's fixed way, once each.

| Kitchen | Old | Forecast for the door fully open |
| --- | --- | --- |
| H, seed 407 | stops at 94 % | 35 % |
| I, seed 408 | stops at 94 % | 35 % |
| E, seed 404 | hand slips at 0.22 rad | 10 %, the slip comes first |

## 3. The trial in the model again

Same ways, same limits as before, door fully open. A way now counts only if the robot keeps off itself.

| Kitchen | Forecast: at least one way |
| --- | --- |
| H | 45 % |
| I | 60 % |
| C | 15 % |
| F | 10 % |

If H or I has one, the one with the most room is run once with physics. Forecast: door opens fully, 50 %. `at_limit` is now recorded for ways found too.

Time for one control step: 5 to 25 % longer.

## What the next step needs

- Scripts: `helpers/`, the others in `one_plan_runs/helpers/`. Kitchens as layout, style, seed: A 7 1 400, B 4 13 401, C 42 54 402, D 12 1 403, E 31 10 404, F 34 24 405, G 9 1 406, H 29 1 407, I 15 1 408, J 35 20 409.
- After this, without physics: does the hold bear the pull in B, E and G (friction, finger force, limit surface), from the records in `one_plan_runs/records/physics/` and the earlier records of the fixed way. Its forecast is written before it is worked out.
