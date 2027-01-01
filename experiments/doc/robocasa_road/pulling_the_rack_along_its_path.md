# Does pulling the rack along its path work on new seeds?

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
