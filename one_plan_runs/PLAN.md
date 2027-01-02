# One plan for the door and the rack, tried in the model only

Written and pushed before the runs it is about. Three test rounds of the script came before: kitchen C (up to 150 tries, no way found with the handle's own four holds) and the old kitchen.

## The question

The robot has one fixed way to open the oven and pull the rack out. It fails in most other kitchens. If the robot may choose, and tries each choice in its model before it moves, does it find a way?

## What is tried

- **A way** is three choices made together: where the robot stands for the door, how the hand holds the handle, and where it stands for the rack.
- **Stands for the door:** up to 160 on a grid in front of the handle, kept only where the robot stands free. **Stands for the rack:** the six free ones nearest to the present one.
- **Holds:** the four the handle offers (front, above, below, behind), and the front hold turned 30, 45 and 60 degrees, so that the hand comes from higher up.
- "Door open" and "rack out" run as one action, so a choice counts only if both work.
- `ActionTrial` is used as it is. No parameter of the repository is changed.
- The present way is tried first, then the others in a shuffled order that repeats.
- At most 45 minutes per kitchen and round; a kitchen stops after 8 ways found.

| Round | How far the door is opened |
| --- | --- |
| 1 | fully, as asked |
| 2 | only as far as the rack needs, at least 1 cm of room: A, D, G 84 %, H, I 88 %, F 96 %, C 60 % |

Round 2 was not asked for. It costs only computing, and it says whether "open fully" is what stands in the way.

## What is measured from outside

After a way is found, its recorded movement is played again and the smallest distance of each part of the robot to every other body is measured. There the rack follows the hand. In the trial the rack stays in the oven, because there it is moved only by friction.

## A check of the trial itself

In the old kitchen the present way works in physics. The trial calls it impossible: the base touches the open door by 5 mm at the stand for the rack. Other ways are found there within 26 tries. So a "no" of the trial is not always right.

## Forecast

Chance that a way is found:

| Kitchen | Round 1 | Round 2 |
| --- | --- | --- |
| A | 70 % | 75 % |
| C | 45 % | 80 % |
| D | 70 % | 75 % |
| F | 30 % | 35 % |
| G | 75 % | 80 % |
| H | 30 % | 55 % |
| I | 30 % | 55 % |

If two kitchens are then run with physics: 35 % each that both jobs are done. The likely reason to fail is a movement the trial does not know: weight, giving way, and the rack held only by friction.

## Two runs with physics: choice and forecast

Written and pushed after round 1 and before these runs.

- Ways were found in G, H and I. G already works with the fixed way, so the failed kitchens with a way are H and I.
- In each, the way with the largest smallest distance is run once:
  - **H, number 141:** 3.5 mm, between hand and door. Front hold turned 30 degrees, stand right before the handle, 0.6 m back, turned 0.5 rad.
  - **I, number 51:** -1.7 mm, the hand into the door while it takes the handle. Front hold turned 45 degrees, same stand, turned 0.9 rad.
- The arm gives way, and its posture is not reset between the jobs, as in the model. The rack action may take hold of the bar twice, as it does in the repository; the model allowed one pull.
- Forecast: the door is let down, 65 % in H and 60 % in I; both jobs are done, 40 % in H and 35 % in I.
