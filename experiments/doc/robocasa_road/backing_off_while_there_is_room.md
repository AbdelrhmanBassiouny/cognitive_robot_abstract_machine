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

**Changed again after the counted round.** The repair failed its own list: setting the temperature in layout 4, seed 1, succeeded both times before and failed both times now. The finger still touches the lever when that way back starts. The repaired way back really drives while it is tried in a copy of the world, so the touch counts against it; the old one was only set down at its goal. That one way back is now no longer tried in the copy first. The results above this change stay as counted. Written before the follow-up runs: only the temperature task runs the changed line, so only it is run again, in layouts 4, 7 and 14 (without the look), twice each: seeds 0 and 1 with the changed code, and seeds 2 and 3, never used before, old against changed: 36 runs. I expect layout 4, seed 1 to succeed again and no run to fail at the way back from the lever. The same list decides whether the repair is wrong.
