# Opening the oven door, pulling the rack out, and where to stand: measure

Written and pushed before the first counted run.

## Part 1: how often do the two jobs work?

| Job | How the kitchen starts | RoboCasa's check |
| --- | --- | --- |
| **Door open** | door shut, rack in | the door is at 90 % of its travel or more |
| **Rack out** | door fully open, rack in | the rack is at 95 % of its travel or more |

- **Seeds:** 60 to 69, once for each job. No seed is swapped. One whose kitchen cannot be built is listed with the reason.
- **Setting:** the kitchen of the oven chain, with the tray on the rack and food on the counter. PandaOmron, layout 2, style 1, MuJoCo physics, collision avoidance on, 45 minutes of computing time at most.
- **What is tried** is what the robot does today (`OpenOven` and `SlideOvenRack`). Nothing is repaired.

## Part 2: is the standing place the main cause of the rack failures?

The claim: the push of the rack picks its standing place with the torso as the food job left it, and then lowers the torso. A place that is free with the torso up may be too tight with it down.

- **Runs:** food job, fold the arm, rack push. *No* return to the start posture. Seeds 40 to 49.
- **As it is:** the code as it is. These runs exist already ([start posture](start_posture_between_jobs.md), "without", commit `2e64cb37e`; since then only documents changed). I use them. I also run them again on this machine, to see whether they come out the same.
- **Corrected:** the same, but places are tested with the torso at the height the push will use. Nothing else changes.
- The push can only be judged where the food job was done. The number of such seeds is given. I expect 5: seeds 40, 42, 43, 44 and 49.

## What counts

- **Done by RoboCasa:** its own check says yes, one simulated second after the robot has finished.
- **Done by our rule:** the same, *and* the robot's plan ended without an error. This is the main number.
- Every run counts once, also a crash or a run out of time. Only a run the machine itself stops, for example for lack of memory, is repeated, and that is written down.
- No value is changed until all runs are done.

Written down beside it: what the robot reported, falls and damage of loose things (limits as before), the hardest press on door and rack, and the time. Ten times a second the run also records door, rack, torso, base, hand and what the robot touches. The cause of a failure is read from that.

## What I expect, and what would prove me wrong

- **Door open:** 8 of 10 (5 to 10). **Rack out:** 5 of 10 (2 to 9), because a test of the pull fails on one machine.
- Below 8 of 10 a job needs repair before the harder chain is worth running. That limit was set earlier, in draft #759.
- **Standing place:** as it is, the rack is in on 2 of 5 seeds; corrected, on 5 of 5.
- **The claim is wrong** if the corrected push still fails on two or more of the seeds 42, 44 and 49, or if it picks the same place as before on them. If it fails on exactly one, the claim is neither supported nor refuted.
- Five seeds are few. Even 2 against 5 gives p = 0.25 in the exact McNemar test, so this can support the claim but not settle it.

## What was tried before

One run of each job on seed 70, not counted, to see that the recording works. The door opened. The rack came out only part of the way, and the plan ended with an error. The expectations above were written before these two runs, and I did not change them.

If a job fails on seeds 60 to 64 in the same way each time, its other five seeds are not run, and the count is given out of 5.
