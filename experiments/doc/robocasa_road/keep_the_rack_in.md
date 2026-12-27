# Does the rack push repeat, and can the robot keep the rack in?

# Results

Run on 27 December 2026, after the measure below was pushed. 60 counted runs, each once. No code was changed between them. "Done" means RoboCasa's check says yes *and* the plan ended without an error.

**The earlier result repeats: with the return to the start posture, the rack push was done 5 of 5 times, and 5 of 5 again.** It can be built on.

**The repair does not reach its goal.** The robot now notices every time the rack comes out and stops it at about 1 to 3 cm. But it could not push the rack back in: every time it needed the second try, it ended with an error.

| | Done | By RoboCasa's check alone | Failed in silence |
| --- | --- | --- | --- |
| **A1** return, old stand | **5 of 5** | 5 | 0 |
| **A2** the same again | **5 of 5** | 5 | 0 |
| **A3** return, corrected stand | **5 of 5** | 5 | 0 |
| **A4** return, old stand, all four jobs | **5 of 5 chains** | 5 | 0 |
| **B1** no return, old stand, unrepaired | **2 of 5** | 2 | 3 |
| **B2** the same with the repair | **2 of 5** | 5 | 0 |
| **B3** no return, corrected stand, repair | **5 of 5** | 5 | 0 |
| **C** rack out, starting half out | **0 of 5** | 0 | 0 |

## A: one machine does not quite repeat itself

A1 and A2 had the same outcome on every seed. But in every push the two recordings part at some point, and the rack's paths then differ by up to 9 mm. With the return this does not matter. Without it, it does. Three rounds of the same code on the same machine, B1:

| Seed | 40 | 42 | 43 | 44 | 49 | Done |
| --- | --- | --- | --- | --- | --- | --- |
| Unrepaired, rounds 1, 2, 3 | n y y | y n n | y y y | n n n | n n n | 2, 2, 2 of 5 |
| Repaired, rounds 1, 2, 3 | y ! y | ! y y | y y y | ! ! ! | ! ! ! | 2, 2, 3 of 5 |

"n" is not done and not noticed; "!" is an error with the rack 1.1 to 1.5 cm out.

So seeds 40 and 42 can go either way on one machine. That may explain the 2 of 5 and 0 of 5 before; it does not prove it. **A single run per seed says little for a push without the return.**

## B: what the repair does and does not do

- **It misses the goal set before.** B2 had to be two seeds better than B1; it is equal. Over three rounds it is 7 of 15 against 6 of 15.
- **It ends the silence.** Unrepaired, 9 of 15 pushes failed and the robot noticed none; the rack was then 18 to 20 cm out in 8 of them. Repaired, no push failed in silence. The rack was at most 1.5 cm out at the end, which RoboCasa still counts as in, so by its check alone it is 15 of 15 against 6 of 15.
- **No second push succeeded.** All 8 times the rack was still out after the hand had left, the run ended with an error. In B3 the rack never came out, so B3 says nothing about the second try.
- **Why:** the hand stops after about 3 cm, still under the oven's front. The lift straight up then presses the gripper against the front, with 170 to 220 N in 7 of the 8. In the eighth, the arm touched the front.
- **Even without that, the second push is not reliable.** With the rack starting 3 cm out and the robot at a fresh stand, the last part of the push alone got the rack in 2 of 4 times (not counted runs, seed 101). The other 2 crept on for 720 simulated seconds and then ended with an error. This was a test I wrote for the pull request; I took it out, because it passes only by chance.
- **Smallest next test:** lift only until the finger is off the bar, draw the hand out from under the front, and only then lift it fully. Then find out why the second push sometimes creeps. Count again, on new seeds too, since these five are now known.

## C: starting half out does not help

I had guessed that the pull fails because the rack starts fully in. **That guess was wrong.** On all five seeds the first 6 cm go well (15.8 to 22 cm). Then, while the hand turns steeper about the bar, the rack goes back in, to 11 to 16 cm, with the hand still pressing on it. On 61, 62 and 64 it then came fully out for a few seconds and went back in again. At the end it stood 5 to 27 cm out, and all five plans ended with an error because an arm, hand or base part touched the oven. Next to look at: the turn itself, and the same runs without the tray.

## Damage

No loose thing fell or was damaged in any run. The rack was pressed with up to 356 N in the pushes and 512 N in the pulls. The repair adds the 170 to 220 N on the oven's front, which would worry me on a real oven.

## Limits

- One kitchen, one oven, one robot, five seeds. The three rounds repeat the same five seeds, so 15 is not 15 different cases.
- The robot is told where the rack is. A real one would have to see or feel it.
- The old stand is only used here to provoke the failure. The pull request keeps the corrected one.
- I expected 4 of 5 for B2 and found 2; 3 of 5 for C and found 0. The rest came as expected or close to it.

## To run it again

Records, versions, patches and commands are on the branch [experiment/rack-stays-in-runs](https://github.com/AbdelrhmanBassiouny/cognitive_robot_abstract_machine/tree/experiment/rack-stays-in-runs/rack_stays_in).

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
