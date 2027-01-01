# Does pulling the rack along its path work on new seeds?

# Results

**Yes: 9 of 10 done with the repair, 0 of 10 without it**, on seeds 70 to 79. I expected 8 and 0. By the rule written before, the repair works.

| | Repaired | Unrepaired |
| --- | --- | --- |
| **Done** | **9 of 10** | **0 of 10** |
| RoboCasa says the rack is out | 10 of 10 | 2 of 10 |
| Hardest press on the rack | 122 to 173 N | 189 to 445 N |
| Hardest press on the tray, robot only | never touched | 224 N, touched on 3 seeds |
| Tray pressed by 100 N or more, by anything | 0 of 10 | 3 of 10 |
| Hardest press on the open door | 411 N | 2439 N |
| Arm on the oven's front | never touched | 318 to 679 N, on all ten |
| Robot on the kitchen island | never touched | 2890 N, touched on 5 seeds |
| Anything fell or tipped over | nothing | nothing |

**The one failure, seed 71.** The first pull brought the rack fully out, but it slid back by about 1.3 cm. The robot went to take hold of the bar again. The bar is then right above the open door, there is no room for the hand at 34 degrees, and it touched the door. RoboCasa still counts the rack as out. This is the same kind of fault in a third place: the *second grip* also prescribes a fixed steepness. I did not repair it after seeing it.

**The new test** was written and committed before the repair. It fails on the old code on both its seeds, 60 and 90, and passes with the repair.

## Limits

- **The open door is still pressed, by up to 411 N**, mostly while the hand lets go of the bar. A real door may not stand that. Letting go is still a fixed list of moves.
- One kitchen, one oven, one robot, one simulator. The robot is told where the rack is and which way it slides. It does not sense force.
- Only the single job was counted: rack fully in, door open. The whole chain of oven jobs, and a rack that starts half out, were not run with the new pull.
- **No second pulling job.** Our drawers are opened by other code that does not go through this action, so the repair would have to be built in there first. That was not cheap. So it is *not shown* that it helps anywhere but on this rack.
- The controller looks one step ahead. On these ten seeds it never got stuck, but nothing tells in advance whether the gap can be passed.

## Run it again

- The test: `pytest --confcutdir=test/experiments_test/robocasa_atomic_tasks_test test/experiments_test/robocasa_atomic_tasks_test/test_slide_oven_rack.py -k out_from_fully_in`, about 4 minutes.
- The counted runs: `bin/round4.sh` on the branch `experiment/rack-pull-cause-runs`, which also holds all reports, logs and versions. About 25 minutes on 4 cores.

# The measure

Written and pushed before the first counted run.

## The change

Two rules went away, because each was shown to be a cause in `why_the_rack_goes_back_in.md`.

- **The recipe of the pull.** It was a fixed list: pull, turn to 66 degrees, pull, turn to 90 degrees, pull, then hold the arm stiff and let the base pull the rest. Now it is one step that prescribes only the path of the bar. Base, torso and arm all move. The hand keeps its tilt, but gives way where it would touch something.
- **The fixed way back.** The robot had to back away 30 cm, whatever stood behind it. Now it backs away as far as there is room.

No number was tuned to this oven, and four tuned numbers went away.

## The runs

- *Repaired* and *unrepaired* (the branch `robocasa-road/keep-the-rack-in`) on seeds 70 to 79, rack fully in, door open, tray as RoboCasa puts it: 20 runs, one each, same machine, three at a time.
- PandaOmron, layout 2, style 1, MuJoCo physics, collision avoidance on, 45 minutes of computing time at most.
- **Done** means RoboCasa's check says yes *and* the plan ended without an error. Every run counts once. Only a run the machine itself stops is repeated, and that is written down.
- Also written down: the hardest press on rack, door and tray, and anything that fell.

Not quite new: an earlier session tried the unrepaired code on seed 70. I have not run any of these seeds with the repair.

## The rule and what I expect

- I expect *repaired* 8 of 10 (6 to 10) and *unrepaired* 0 of 10 (0 to 2).
- **The repair works** if *repaired* is done on at least 7 of 10 and on at least 5 more than *unrepaired*.
- **I am wrong** if *repaired* is done on 4 or fewer: then the good result on seeds 60 to 64 was luck. 5 or 6 is a help, not a repair.
