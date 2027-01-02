# Is B's door stiff in RoboCasa's own program too? Results

**Corrected later: the door is stiff, not stuck, as this page first said.** How hard it is depends on the speed: about 150 N at the handle at 0.2 rad/s, 260 N at 1 rad/s. Pulled slowly, the robot opens it fully: see `SLOW_PULL_RESULTS.md`.

2 January 2027. No robot touches anything here. The forecast is in `PLAN.md`, pushed before. Nothing is repaired.

**Yes. The fault is in RoboCasa's own model of oven 051.** Without any of our code its door rubs on both front walls of the oven, at the same angles and by the same 0.2 mm as with our code, and takes the same torque. Our compiling and solver settings change that by 4 %. Of the 21 ovens this is the only door that gets this stiff on its way.

## B, oven 051

Torque on the door's joint to open it at a steady speed, with the weight of the door carried. At the handle it is torque over 0.44 m.

| | Touches the oven | Most torque at 0.2 rad/s | Most torque at 1 rad/s, the speed of the run |
| --- | --- | --- | --- |
| RoboCasa's own program | 0.28 to 0.57 rad, 0.22 mm deep | 67 N m | 115 N m, or 260 N at the handle |
| The same model with our solver settings | the same | 64 | 111 |
| Our model | 0.28 to 0.57 rad, 0.22 mm deep | 64 | 111 |
| Our model with RoboCasa's solver settings | the same | 67 | 115 |
| A free door, for comparison | nowhere | 4 | 20, only to get it moving |

- The touching shapes, a box of the door and the two front walls, have the same size, place, friction (1.0), margin (0) and softness in both models.
- 260 N is what the robot pulled with when its fingers slid off (about 250 N). Its two pads bear 280 N at the very best, along their faces only. So the grip gives way just about there.
- Why it touches: the hinge sits 8 mm above the door's lower edge and 18 mm in front of its back. So that edge swings back while the door opens, and it reaches furthest back at 0.43 rad. There it is 0.2 mm inside the front of the two walls. That is where the torque is highest. This small overlap makes a press of 1500 to 2900 N, and friction does the rest.

## All 21 ovens, RoboCasa's own program

| Oven | Touches | Most torque, 0.2 and 1 rad/s | |
| --- | --- | --- | --- |
| 051 (kitchen B) | 0.28 to 0.57 rad, 0.22 mm | 67 and 115 N m | stiff; the robot opens it only when it pulls slowly |
| 050 (J) | 0 to 0.14 rad, 0.23 mm | 43 and 68 N m | stiff at the start, but the robot has opened it |
| 038 (F) | 0 to 0.15 rad, 0.1 mm | 5 and 20 N m | opens like a free door |
| the other 18 | nowhere | 4 and 20 N m | free |

J and F in our model give the same touching and 40 and 4 N m at 0.2 rad/s.

## Forecast

| Question | Forecast | Result |
| --- | --- | --- |
| B is stiff ("stuck" in the forecast) in RoboCasa's own program | 80 % | yes |
| J opens with little torque | 75 % | no: 43 N m at the start, though it opens |
| F opens with little torque | 70 % | yes |
| Ovens that touch while opening | 3, between 2 and 6 | 3 |
| Ovens over the limit of 60 N m | 1, between 1 and 3 | 1 |

## Limits

- The forecast called a door "stuck" at more than 60 N m at 0.2 rad/s. That was the wrong word: B, with 67, still opens at that speed. The better sign is that it takes as much as the best grip bears at the speed of the run.
- RoboCasa asks for MuJoCo 3.3.1. Both sides ran with MuJoCo 4.0.1, the version here. The sizes and places of the shapes do not depend on it; the exact torque may.
- RoboCasa scales each oven to its kitchen. I looked at each oven in one kitchen only, so another kitchen may make another door touch.
