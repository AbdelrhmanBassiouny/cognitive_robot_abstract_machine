# Three kitchens with a box handle: the handle is found, and all three now end at the door

The handle is found on 21 of 21 ovens (before: 3). In the three kitchens that used to end at once, the robot now gets hold of the handle or near it, and then **none of the three doors opens fully**. My forecast of where each would break was wrong in all three; only "0 of 3 whole jobs" was right.

**In B our own code jams the door.** When we cut the handle off the door, the door gets new collision pieces that RoboCasa does not have. In B they stick 2.1 cm into the oven body, in J 1.7 mm.

| | layout, style, oven, seed | forecast | where it ended | seen |
| --- | --- | --- | --- | --- |
| B | 4, 13, 051, 401 | door opens, rack fails (65 %) | door at 0.146 of 1.150 rad | The door stands ajar before the robot touches it and never moves. Both fingers hold the bar with about 70 N from 12.2 to 13.3 s, then slip off. |
| E | 31, 10, 043, 404 | door stops some percent short (65 %) | door at 0.162 rad | Held from 19.5 to 21.1 s. The door opens to 0.218 rad, the hand tilts by up to 7 degrees against the door, the fingers press unevenly (about 30 and 120 N) and it slips off. |
| J | 35, 20, 050, 409 | door opens, rack fails (45 %) | before the door was pulled | The door creeps open by itself, 0.02 to 0.087 rad. A finger presses on the door with 500 to 600 N and never gets round the bar properly. Stopped because link 7 came into the door glass. |

One run each: this says where that run broke, not how often. `PLAN.md` named in advance what would show me wrong: "a hand that cannot hold a found box handle". That happened. So finding the handle was needed, but was not the whole repair.

## Causes, and how sure

**B, jammed door: our splitter. High.** After the runs I let only the simulation run for 2 s, robot still, once with the handle cut off and once without. These are four extra looks at the model, not counted runs.

| | handle cut off (as in the runs) | handle left on the door |
| --- | --- | --- |
| B | the door springs to 0.146 rad and stays jammed; pieces 2.1 cm inside the oven body | stays shut, touches nothing |
| J | creeps open, 0.029 rad after 2 s; pieces 1.7 mm inside | stays shut (0.0004 rad) |
| E | stays shut, touches nothing | not looked at |
| A (the old kind of oven, 033) | stays shut, touches nothing | not looked at |

The cutting builds new solid pieces from the look of the door. This was so before too, but only now are these ovens cut at all. A likely repair: the door keeps only RoboCasa's own solid shapes. Not done and not tested.

**J, the finger that does not get round the bar: medium to low.** There are only 2.1 cm between bar and door, and the door was moving at the same time. Which of the two matters is not separated.

**E, the slip: not settled.** The door is free and light (6 kg). The bar is flat, 12 mm thick and 32 mm high, and the grip is about 1 cm deep. In the round-bar oven the same hand in the same pose at the same door speed does not tilt. That the hand cannot turn about a flat bar is a guess, not tested.

**In B and E the robot did not notice its empty hand.** In B it went on for about 5 s. The error then says that the door no longer moves, which is true but not the reason.

## What this means

- B's stuck door looked like the first case for learning by trying. It is not: it was made by our own model. A robot that learned from it would have learned our mistake.
- E is the only one of the three whose cause the model's distances do not show. It is one run.
- Nothing was repaired after the runs.

## Files

`PLAN.md` (pushed before the runs), `records/` (runs, and the handles of 21 ovens), `helpers/` (`handle_check.py` the 21 ovens, `settle_look.py` the jam, `box_look.py` the hold), `analysis.yaml`.
