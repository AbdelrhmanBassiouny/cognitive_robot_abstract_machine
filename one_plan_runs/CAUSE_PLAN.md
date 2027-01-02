# Why the door stops: plan and forecast

Written and pushed before the runs with the hand fastened, after a look at the records of the two runs of `RESULTS.md`. Diagnosis only, nothing is repaired.

## What the records already show

- Until the door is at 0.75 rad the hand holds: it slides less than 4 mm in both kitchens, and the joints lag as usual.
- Then the movement stops with a jolt. Within 0.04 to 0.12 s the arm's motors go to their limits. Only then the hand slides on the handle.
- At that moment the arm touches the robot's own body: link 6 comes within 2 mm of the base's support in H, link 5 touches the foot of the arm in I. My recording left out touches of the robot with itself.
- In the model the arm goes on, through the robot's own base, by up to 76 mm in H and 96 mm in I.
- The robot's description asks the planner to avoid the kitchen only. Of 5152 pairs it keeps apart, none is within the robot.

## Runs, one each

| Run | Hand fastened while the door is pulled | Forecast |
| --- | --- | --- |
| H, way 141 | yes | stops at the same place, 0.72 to 0.85 rad: 85 % |
| I, way 51 | yes | stops at the same place, 0.72 to 0.85 rad: 85 % |
| B, the repository's way | yes | door opens fully: 70 % |
| E, the repository's way | yes | gets past 0.22 rad, where the hand slipped: 90 %; opens fully: 40 %, else its own body stops it |
| I, way 166 | no | door opens fully: 60 %; both jobs: 40 % |

The last run was not asked for. In the model way 166 keeps 162 mm between the arm and the robot's own base, so it asks the opposite question: does a way work that passes this check?

If H and I open fully with the hand fastened, the fingers are the reason and the explanation above is wrong.

The fastening is a weld in the physics only, in `helpers/weld.py`. It is released when the pull ends.
