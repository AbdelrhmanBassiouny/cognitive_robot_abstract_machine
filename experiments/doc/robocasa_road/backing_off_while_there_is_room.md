# Backing off only as far as there is room

After many jobs the robot drives its base straight back to get clear of what it stood at. It asked for a fixed distance (10 to 30 cm). With something solid behind it, it stopped short and the whole plan failed, although less would have done. Now it backs off as far as there is room, and fails only where that is less than 2 cm, naming what was in the way.

## The measure, written before any counted run

**Old against new:** the code with and without the repair, same machine, same seeds, three runs at a time. Runs from the same seed can end differently, so each is done twice.

| | Runs |
| --- | --- |
| **Food job** (open the door, pull the rack out, put the food on the tray) | seeds 200 to 209, never used before; 2 times; old and new: 40 runs |
| **Sink tasks**: water on, water off, turn the spout, set the temperature | seeds 0 and 1; layout 14 (about 8 cm of room) and the roomy layouts 4 and 7; 2 times; old and new: 96 runs |
| **Layout 14 again, without the look for room** | An earlier check refuses to start there. It is not part of this repair, so it is switched off in memory to reach the way back: 32 runs |

**Done by hand in every food run:** the base is set back to where it stood at the start before the rack is pulled, as in the earlier reports. Without that the rack pull fails first. So the food numbers say nothing about the whole oven job on its own.

**Taken down for each way back:** asked, went, how it ended, what is near afterwards, and the hardest press of the robot on anything meanwhile (force between two bodies, averaged over 5 steps of the physics, floor and hand apart). Also the hardest press of the base over the whole run, and whether the task or job succeeded.

**I expect:**

1. Food: the old way back fails on most seeds that reach it, the new one on none. The food job succeeds more often.
2. Layout 14 as it is: refused by the earlier check, old and new alike.
3. Layout 14 without that check: old always fails at the way back, new always gets past it.
4. Roomy layouts: no difference, and the whole distance is used.
5. No press of the base on anything behind it.

**The repair is wrong if** one of these happens:

- The base or arm presses harder than 5 N on something behind the robot during a new way back.
- The food job succeeds no more often than before among the runs that reach the way back.
- In a roomy layout a new way back is more than 1 cm shorter than the old one.
- A sink task or food job that succeeded both times before fails both times now.
- After a shortened way back the next step fails because the hand is still caught. Then 2 cm is too little.

Two uncounted tries of the new code came first, to test the measuring itself: food with the known seed 40 (went 11.6 of 20 cm) and water on in layout 14 without the look (went 3.1 of 30 cm). Both succeeded, with no press.

**Changed after a first round.** The sink tasks with seed 0 ran once with a first version of the repair. That round is not counted. It showed that leaving the sink was given 5 seconds in all, however well it went, so a way back that stopped short was cut off. The repair was changed for that and everything starts again. So seed 0 at the sink is no longer unseen; seed 1 was added because it is. No food run had ended.

**Changed again after the counted round**, because the repair failed its own list. Setting the temperature in layout 4, seed 1, succeeded both times before and failed both times now. The finger still touches the lever when that way back starts. The repaired way back really drives while it is tried in a copy of the world, so the touch counted against it. That one way back is no longer tried in the copy first. Only the temperature task runs the changed line, so only it was run again: 36 runs, planned in writing first, with seeds 2 and 3 never used before.

## Results

Successes, two runs per seed. "Counted" is the repair the measure was written for, "final" has the change above.

| | Old | Counted | Final |
| --- | --- | --- | --- |
| Food job, 10 seeds, **base set back by hand** | 1 of 20 | 1 of 20 | not run again |
| Layout 14 as it is, 4 tasks | 0 of 16 | 0 of 16 | not run again |
| Layout 14 without the look | 0 of 16 | 4 of 16 | temperature still 0 of 4 |
| Layouts 4 and 7 | 12 of 32 | 18 of 32 | temperature 2 of 8 (old 2, counted 0) |
| Temperature on the unseen seeds 2 and 3 | 1 of 12 | | 2 of 12 |

- **Better both times:** water on in layout 14 (seeds 0 and 1), the spout in layout 4 (seed 1) and layout 7 (seeds 0 and 1), water off in layout 7 (seed 1), temperature in layout 7 (seed 3).
- **Worse both times:** layout 4, seed 1, temperature; succeeds again with the final code. On layout 4, seed 3, the old code succeeded once in two and the final one in none. Those runs ran out of time before they reached the changed step, as one of the two old runs did.
- **Hardest press on anything behind the robot: 0 N**, in every way back and over every whole run.

**What I expected, and what came:**

1. Food: **not answered.** Only 3 of 40 runs reached the way back (old 1, new 2), all with room for the whole 20 cm. The others failed earlier, at the door, the rack or the grasp, old and new alike.
2. Layout 14 as it is: refused, old and new. As expected.
3. Layout 14 without the look: old never got past the first way back, the repair always did, by about 3 cm. But 6 of the 16 runs of seeds 0 and 1 then failed at a *later* way back, where the base already stood against the stove and went less than 1 cm. **Partly wrong.**
4. Roomy layouts: 29.5 cm against 29.3 where there is room. Layout 7 is not always roomy: some later ways back there had only 15 to 22 cm, which the old code could not handle.
5. No press. As expected.

**Against the list of what would prove it wrong:** one point was met and led to the change above. The food point is met by the letter (1 of 2 against 1 of 1), on far too few runs to say anything. One point stays open: in layout 14, seed 2, the temperature task fails after a way back of 3 cm because the gripper grazes the counter by half a millimetre. More room might have avoided that.

**Tests:** of 18 related test files the old code fails 17 tests and the final code 8, none of them new. 15 files were last run on the counted code; the changed line does not run in them. Two of the 8 are about stored trials; a 19th error, the stored runs file, cannot load here, old or new, because the generated database module is not built.

**Limits.** One machine, simulation only, four sink tasks, three layouts. Three ROS message packages and the database module are stand-ins. The repetitions at the sink mostly ended alike, so they count for little more than one run each. The food job's gain rests on the three known seeds of the earlier report.

**Left open, not touched:** the look for 30 cm in `LiftTheHandOutOfTheSinkAction`; a later way back where the hand is free but the base has no 2 cm left; the 5 seconds in all that any statement gives an action made only of steps decided later; the fixed distances in `oven_rack_push.py` (0.3 and 0.2), `PullTheHandAwayFromTheLeverBarAction` and `episode.get_clear`; the fixed hand rises; the rack pull's missing stand.

Logs, scripts and the analysis step by step: branch `experiment/back-off-while-there-is-room-runs`.
