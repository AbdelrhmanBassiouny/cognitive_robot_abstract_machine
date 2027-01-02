# The whole oven job in other kitchens: 2 of 20, and both in one kitchen

The unchanged code that did 12 of 15 in its one kitchen did the whole job in **2 of 20** runs elsewhere: both runs in kitchen G, none in the nine others. I had forecast 2. Ten kitchens, two seeds each (400 to 419), nothing set by hand, no number tuned, nothing repaired.

**None of the 18 failures is a real case for learning from experience.** In each, the robot's own model of the kitchen showed the problem before it moved. The code did not look, or used a fixed number.

**The widest limit was found without running:** RoboCasa has 21 different ovens, and the code finds the door handle on only 3 of them. 51 of the 60 kitchen styles fail at once.

## Each kitchen

What differs between the kitchens is in `PLAN.md`. Both seeds of a kitchen ended the same way in all ten, so this is closer to 10 cases than to 20.

| | layout, style, oven | seeds | door open | rack out | food, rack in, door shut, oven on | first thing that went wrong |
| --- | --- | --- | --- | --- | --- | --- |
| A | 7, 1, 033 | 400, 410 | done 2 of 2 | 0 of 2 | not reached | The rack stops at 0.27 and 0.28 of 0.32 m. The arm's foot is 8 mm from the open door and the hand 6 mm, and the robot cannot get out of that corner. |
| B | 4, 13, 051 | 401, 411 | 0 of 2 | not reached | not reached | No handle known; programming error at once. |
| C | 42, 54, 052 | 402, 412 | 0 of 2 (door is open) | not reached | not reached | Door fully down, but the hand cannot back out of the handle: it would have to go lower, and the torso is at its bottom. |
| D | 12, 1, 033 | 403, 413 | 0 of 2 | not reached | not reached | The robot never gets to its place to stand: that is 3.6 cm from a cabinet, and it keeps 5 cm. |
| E | 31, 10, 043 | 404, 414 | 0 of 2 | not reached | not reached | No handle known, as B. |
| F | 34, 24, 038 | 405, 415 | 0 of 2 (door is open) | not reached | not reached | The door stops at 1.114 of 1.150 rad; torso at its bottom, an arm joint at its limit. |
| G | 9, 1, 033 | 406, 416 | done 2 of 2 | done 2 of 2 | all done 2 of 2 | nothing |
| H | 29, 1, 033 | 407, 417 | 0 of 2 (door is open) | not reached | not reached | The door stops at 0.987 of 1.050 rad, as F. |
| I | 15, 1, 033 | 408, 418 | 0 of 2 (door is open) | not reached | not reached | The door stops at 0.984 and 0.985 of 1.050 rad, as F. |
| J | 35, 20, 050 | 409, 419 | 0 of 2 | not reached | not reached | No handle known, as B. |

"Door is open": RoboCasa's check says yes (it asks for 90 %), but our job ended with an error, so it does not count as done and the chain stops.

| of 20 runs | reached | RoboCasa's check | no error of ours | done | forecast reached | forecast done |
| --- | --- | --- | --- | --- | --- | --- |
| door open | 20 | 12 | 4 | 4 | 20 | 10 |
| rack out | 4 | 2 | 2 | 2 | 10 | 5 |
| food onto the tray | 2 | 2 | 2 | 2 | 5 | 3 |
| rack in | 2 | 2 | 2 | 2 | 3 | 3 |
| door shut | 2 | 2 | 2 | 2 | 3 | 2 |
| oven on | 2 | 2 | 2 | 2 | 2 | 2 |
| **whole job** | | | | **2** | | **2** |

## The good kitchen is not a safe one

For its film I ran seed 406 once more, the same seed and the same code. **This time it failed:** while the robot pushed the rack in, its elbow (link 5) came 1 mm into the oven door and the run was stopped. That run is not counted, the rule was one run per seed. The two runs are the same until 29.9 s, then drift apart: 1 mm at 40.6 s, 1 cm at 44.3 s, in the rack job. So G works with very little room to spare, and "2 of 2" there must not be read as "works".

By the same rules this failure would be group 2: the model shows how near the elbow comes to the door.

## The causes, sorted

One cause per failed run, for the first thing that went wrong. The groups were set in `PLAN.md` before the runs.

| group | runs | which | how sure |
| --- | --- | --- | --- |
| 1. A number that fits only the old kitchen | **8** | D: the fixed 0.45 m to the side of the handle. F, H, I: "open all the way to the stop", with the handle held from the front | high for D; medium for F, H, I |
| 2. Assumed and not checked | **10** | B, E, J: that the handle is known. C: that the hand can let go at the end. A: that the stand fits the whole pull | high for B, E, J; medium for C and A |
| 3. Could not be known before trying | **0** | | |
| 4. No way with this robot | **0** | | see below |

- **The line between 1 and 2 is thin.** A fixed number that fails is also one nobody checked. I put a run into 1 where the record or the model shows another value that works. Someone else could move D, F, H and I to group 2. Nothing would move to group 3.
- **Why none is in group 3.** Every one of these limits is geometry: distances, joint limits, a missing handle. The door's weight, 3.5 to 32 kg, decided nothing that I saw: the 24 kg door of C opened fully. (The 32 kg door of B was never touched.)
- **This does not mean such cases do not exist.** The simulation gives nearly all ovens the same friction and has no stuck parts, so it could hardly show one. And 16 of 20 runs ended at the door, so what would have gone wrong later was not seen.

### What was checked in the model

No physics: 90 places to stand around the handle, 4 starting postures of the arm each, and whether anything touches. A "no" means that none of these tries worked; it is no proof. A "yes" is for one posture, not for the whole motion.

| | question | answer |
| --- | --- | --- |
| F, H, I | Can the hand still hold the handle when the door is all the way open? | Held from the front: never reached. Hand turned to come from higher up, by 90 degrees: reached 64 to 74 times, always touching the door (F also tried at 30 and 60, H at 45) |
| C | Can it back out of the handle with the door open? | Front hold: no, not even 3 cm. Hand turned by 90 degrees: yes, 15 free postures |
| D | Is there a free place to stand that reaches the handle? | Yes, 31 free postures |
| A | Is there a place from which the rack comes all the way out? | Yes, 24 free postures |

So for F, H and I the hand cannot hold the handle to the very end, whatever the stand. That alone would be group 4. But the job does not need it: the door was already 94 to 97 % open, enough for RoboCasa. So it is the goal that was wrong, not the robot.

## Presses above 70 N

70 N is what one finger can press with.

| Job | on | with | kitchens | hardest |
| --- | --- | --- | --- | --- |
| door open | door handle | a finger | A, G | 1111 to 1208 N |
| door open | door handle | the palm | C | 640 and 649 N |
| door open | door handle | a finger | F, H, I | 94 to 112 N |
| rack out | oven | the palm | A | 845 and 943 N |
| rack out | rack | the palm | A | 941 and 1145 N |
| rack out | rack | a finger | G | 106 and 108 N |
| rack in | rack | a finger | G | 187 and 195 N |
| door shut | door handle | a finger | G | 813 and 937 N |
| oven on | knob | a finger | G | 127 and 1331 N |

**The two good runs are not gentle.** Shutting the door pressed 110 to 124 N in the old kitchen and 813 to 937 N here; the knob in one run 1331 N. The high ovens (A, G) press hardest. The cause was not looked into.

## Against the forecast

- Whole jobs 2, as forecast, but in the wrong place: I expected A and G to do about one each and a low kitchen to get far. **No low kitchen got past the door** (0 of 14 runs, forecast 6).
- The rack plates of C and F, where I expected the break, were never reached.
- Sorting: I had forecast about 11 in group 2, 5 in group 1, at most 1 each in 3 and 4. It is 10, 8, 0, 0.
- None of the three things that would have shown me wrong happened.

## What the numbers do not say

- **2 of 20 is not the rate for RoboCasa.** Five of the ten kitchens have the one oven the code knows best; in a fair sample about 1 in 20 would. Over all styles the rate would be lower.
- Kitchen G worked twice. Two runs in one kitchen are nearly the same case, and a third run of it failed. So that is one kitchen of ten, sometimes.
- The causes are read from the records and checked in the model. None was tested by changing the code.
- One robot, one rack level per oven looked at, and the simulation tells the robot where everything is.

## Notes on the runs

- The first 6 runs had one past the door (400), so the rule to stop did not apply.
- No run was repeated or stopped for memory. Time 0 to 800 s of computing each.
- Films, run once more after the count and not counted: `films/kitchen_G_rack_in_fails_seed_406_repeated.mp4` (ended differently from the counted run, see above) and `films/kitchen_H_door_stops_seed_407.mp4` (ended as the counted run). The camera rides on the robot, so the hand is often outside the picture, in H most of the time. Their reports are in `records/films_not_counted/`.
- `helpers/` holds the scripts, `records/` every run, `records/reach.jsonl` and `reach_rack.jsonl` the checks in the model.
