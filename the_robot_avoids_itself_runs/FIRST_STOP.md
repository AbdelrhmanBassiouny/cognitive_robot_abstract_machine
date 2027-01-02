# The robot avoids itself: results so far

2 January 2027. **Stopped as planned after the first runs.** With the new rule as written, no job starts at all. Nothing was tuned.

## What happened

| | Old | New |
| --- | --- | --- |
| Other RoboCasa tasks, seed 0, that the old code completes | 9 done | 0 of 9, all refuse before the robot moves |

The nine are CloseOven, NavigateKitchen, OpenDrawer, OpenOven, PreheatOven, SlideOvenRack, TurnOnSinkFaucet, TurnOnStove and TurnSinkSpout. Fourteen more were tried with the old code and failed there, so they show nothing. My forecast, 70 % that no done job fails twice, was wrong. Each job ran once; they fail for the same reason, before any motion, so a second run would show nothing new.

## Why

One pair: link 5 and link 7 of the arm. They are never more than about 22 mm apart, whatever the wrist does, and 20 mm in the start posture (`helpers/pair_5_7.py`). The rule asks for 30 mm. Before a job starts, the robot looks for a place where it keeps every such distance, and there is none.

- In the places looked at in two tasks it is the only pair of the robot's own parts that is too near.
- The two can really touch: below about 0.7 rad of joint 6 the distance is 0. So RoboCasa's physics is right to check them, and leaving the pair out loses part of that. Link 5 and the hand would still be checked.
- I had seen the 22 mm before the runs and took it for harmless. I had not looked at the check for a free place.

- The two other robots here with the same kind of arm, GARMI and the Franka with two arms, leave this pair out by name in their lists, and link 5 with the hand as well. Their lists give the reason as "Unknown".

**A possible reason why the rule was left out.** The history does not say: the line came with a copy of the whole code. But that place check says in its description that it also keeps the robot from its own other bodies. So its author had that in mind, and would have met this same refusal. This is a guess.

## Not run

The whole oven jobs, H, I and E, the trial in the model, and the time per step. The hold calculation comes after them.
