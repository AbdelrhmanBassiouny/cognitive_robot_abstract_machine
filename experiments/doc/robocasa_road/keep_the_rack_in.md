# Does the rack push repeat, and can the robot keep the rack in?

# The measure

Written and pushed before the first counted run.

## The question

The push of the rack *without* the return to the start posture came out differently on two machines: 2 of 5, then 0 of 5 ([earlier results](open_door_and_pull_rack.md)). So the result *with* the return, 5 of 5 ([start posture](start_posture_between_jobs.md)), must be repeated before anybody builds on it.

## The runs

All with the PandaOmron, layout 2, style 1, MuJoCo physics, collision avoidance on, 45 minutes of computing time at most, three runs at a time. A and B do the same two jobs, food onto the tray and rack in, on seeds 40, 42, 43, 44 and 49. The arm is folded between the jobs.

| Name | Return to the start posture | Stand | Code | I expect |
| --- | --- | --- | --- | --- |
| **A1** | yes | old | as it is | 5 of 5 |
| **A2** | yes | old | as it is, the same again | the same as A1, run for run |
| **A3** | yes | corrected | as it is | 5 of 5 |
| **A4** | yes | old | as it is, all four jobs | 5 of 5 chains |
| **B1** | no | old | as it is | 1 of 5 (0 to 2) |
| **B2** | no | old | keeps the rack in | 4 of 5 |
| **B3** | no | corrected | keeps the rack in, as in the pull request | 5 of 5 |

A4 costs only computing time and comes last of A. B3 is not part of the comparison; it shows the code as it would be used.

**C:** pull the rack out, seeds 60 to 64, with the rack starting *half* out (15.8 cm) as in RoboCasa's own job, and the tray on it as in our kitchen. I expect 3 of 5 (1 to 5). Nothing is repaired; the cause of each failure is read from the recording.

## What "keeps the rack in" means

The robot is told where the rack is. While the hand leaves the rack and the base backs away, it stops as soon as the rack has moved by more than 1 cm. Then it opens the hand again, lifts it off, takes hold of the bar again, pushes the rack back in, and leaves once more. After two tries in all it ends with an error instead of silence.

## What counts

- **Done:** RoboCasa's own check says yes one simulated second after the robot has finished, *and* the plan ended without an error. This is the number given.
- A push can only be judged where the food job was done. I expect all five.
- Every run counts once, also a crash or a run out of time. Only a run the machine itself stops is repeated, and that is written down. Tries before the counted runs use other seeds.
- The code of B is fixed, pushed and named before B2 and B3 start. It may be written while A and B1 run. No other value is changed.
- Written down beside it: whether the robot noticed a failure, how far the rack was drawn out, how often it tried again, damage to loose things, and the hardest press on the rack.

## What would prove me wrong

- **The earlier 5 of 5 does not repeat** if A1 or A2 has a failed push. This then goes to the top of the results, before any repair.
- **One machine does not repeat itself** if A1 and A2 differ on any seed. Then no single run on five seeds can be trusted, the ones here included. I also compare the recorded path of the rack, not only the outcome.
- **The repair does not help** if B2 is not at least two seeds better than B1, or if a rack is left out without an error in B2 or B3.
- If B1 is 4 or 5 of 5 on this machine, B2 cannot show a difference, and I say so.
- Five seeds are few. Even 0 against 5 gives p = 0.06 in the exact McNemar test.

## Added after A1, A2 and B1, before any run of B2 or B3

A1 and A2 had the same outcomes, but their recordings differ slightly from some point in each push on. So one machine does not repeat itself exactly, and a push that is close to an edge can go either way. B1 gave 2 of 5. To see how much of B is chance, B1 and B2 each get **two more rounds** on the same five seeds, with the same code. The comparison planned above stays the first round alone; all three rounds together (15 against 15) are given beside it. I expect 3 to 7 of 15 without the repair and 12 or more of 15 with it.

The rack counts as drawn out by its distance from fully in, more than 1 cm, not from where it was when the hand let go. A push that stopped short is then tried again too.

## If time or money runs short

A comes first, then B, then C. What is left out is named.
