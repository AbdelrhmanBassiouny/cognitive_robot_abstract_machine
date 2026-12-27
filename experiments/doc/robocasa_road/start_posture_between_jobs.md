# Back to the start posture between the oven jobs: measure

Written and pushed before the first counted run.

## The question

In [the first oven chain](first_chain.md) each job alone was done 20 of 20 times and the whole chain 0 of 15 times. The main cause found: the food job leaves the torso raised, and the push of the rack was built for a lowered one. How much of the loss does the simplest repair win back? It is a baseline for later ideas, not a solution.

## What is compared

The same chain of four jobs (food onto the tray, rack in, door shut, oven on), in the same kitchen, on the same seeds:

| Name | Before each job but the first, the robot |
| --- | --- |
| **Without** | folds its arm |
| **With** | folds its arm, then brings arm, torso and gripper back to where they were at the start of the run |

On seed 2, not counted, I looked at what differs from the start after the arm is folded. It was only two things: the torso stood 17 to 34 cm higher, and the gripper was open instead of closed. So "with" changes exactly these two. Where the robot's base stands is left alone.

- **Seeds:** 40 to 49, never run before by anybody. One run each way, so 20 runs.
- **Setting:** PandaOmron, layout 2, style 1, MuJoCo physics, collision avoidance on, 45 minutes of computing time at most.
- **One thing is new for both:** the oven door is solid now (pull request #757). It no longer shuts through a rack that sticks out. So "without" here is not the same as "with folding" in the first chain, and the two must not be put together.
- At most three runs at a time, and nothing else beside them.

## What counts

The same rules as in the first chain:

- A **job is done** when RoboCasa's own check says so, one simulated second after the robot has finished.
- A **chain is done** when every job was done at its turn *and* all four checks still say so at the end *and* no plan raised an error.
- A **failure** is everything else. A plan that raises ends the chain, and the jobs after it count as not done.
- Each run counts once. Only a run the machine itself stops, for example for lack of memory, is repeated, and that is written down.
- No value is changed until all 20 runs are done.

**Main number:** chains done, of 10, with and without. As the seeds are the same, the two are compared seed by seed, with the exact McNemar test (two-sided).
**Second number:** rack in at its turn, of 10, with and without.

Also written down: damage (same limits as before), other joints of the kitchen that moved, time.

## Could the robot have noticed?

The robot is told by the simulation where everything is. For every job that is not done, and every job that is undone later, three answers are written down:

1. **Did it notice?** Yes, if its own plan ended with an error during that job.
2. **Could it have noticed from what it is told?** Yes, if the position it is told of the thing the job moves (rack, door, knob, food) is off by more than RoboCasa's check allows. The number is given.
3. **From what in a real kitchen?** My judgement in words, not a measurement: seeing it, feeling it, or neither.

## What was tried before

One run with the repair on seed 2, not counted, to see that it runs. All four jobs were done, at their turn and at the end. The expectations below were written before that run ended, and I did not change them.

## What I expect

- **Without:** 0 or 1 of 10 chains. The rack is in at its turn in about 3 of 10, as before with folding (3 of 10).
- **With:** about 5 of 10 chains, and I would not be surprised by anything from 3 to 7. The rack is in at its turn in about 8 of 10.
- **What will still go wrong with the repair:** the food job itself (it worked on only 1 of 4 seeds while building, but on all 10 counted seeds), the door left a little open, and long searching for the knob.
- **The robot will not notice** most racks left half-way without an error, although it is told where the rack is.
- With ten seeds, a difference of 0 to 5 gives p = 0.06. So even if I am right, this may not reach the usual 0.05.

I would be wrong about the cause if the rack got in no more often with the repair than without.

# Results

Run on 27 December 2026, after the measure was pushed, at commit `2e64cb37e`. Nothing was changed in between, no run was repeated, and nothing else ran beside them.

**Chains done: 5 of 10 with the return to the start posture, 0 of 10 without.** All five seeds that differ go the same way: exact McNemar test, p = 0.06. That does not reach the usual 0.05, as said before the runs. The 95 % intervals are 19 to 81 % and 0 to 31 %.

**Rack in at its turn: 5 of 10 with, 2 of 10 without** (three seeds differ, all the same way, p = 0.25).

**The food job failed on the same 5 seeds both ways**, so those chains never reached the repair. On the 5 seeds where it worked, the rest of the chain was done 5 of 5 times with the repair and 0 of 5 without.

"y" is done, "n" is not done, "!" means the plan raised an error, "–" is never reached. The last column asks all four jobs again at the end.

| Seed | Without: food, rack, door, on | At the end | With: food, rack, door, on | At the end |
| --- | --- | --- | --- | --- |
| 40 | y y y y | y y **n** y | y y y y | y y y y |
| 41 | n! – – – | n n n n | n! – – – | n n n n |
| 42 | y n y y | y n y y | y y y y | y y y y |
| 43 | y y y n! | y y y n | y y y y | y y y y |
| 44 | y n y y | y n y y | y y y y | y y y y |
| 45 | n! – – – | n n n n | n! – – – | n n n n |
| 46 | n! – – – | n n n n | n! – – – | n n n n |
| 47 | n! – – – | n n n n | n! – – – | n n n n |
| 48 | n! – – – | n n n n | n! – – – | n n n n |
| 49 | y n y y | y n y y | y y y y | y y y y |

**Both ways of counting give the same result here.** By RoboCasa's check alone it is also 5 and 0. No chain ended because of an error although the check said yes; in the first chain that happened in 4 of 15, always at the rack. All 11 errors here came with a job that was not done.

## What went wrong, and could the robot have noticed?

| What | Seeds | Did it notice? | Could it have, from what it is told? | In a real kitchen |
| --- | --- | --- | --- | --- |
| Food wider than the gripper opens (8.5 to 11.7 cm against 7.9 cm) | 41, 46, 47, 48, both ways | yes, with an error | yes, and before starting: both widths are known | by seeing it |
| The base stopped getting nearer to its goal during the food job | 45, both ways | yes, with an error | yes, the food is not on the tray | by its wheels |
| Rack 18 to 20 cm out after its job | 42, 44, 49 without | **no** | yes: it is told a place 18 to 20 cm from the goal | by seeing it |
| Oven door wide open again after the knob was turned | 40 without | **no** | yes: the door is told to be fully open | by seeing it |
| Knob not turned after 50 tries (462 s) | 43 without | yes, with an error | yes: the knob is told to be at zero | by seeing it |

The 4 failures the robot did not notice are all in the runs without the repair, and one look at the position it is told would have shown each of them.

## Against what I expected

- With the repair 5 of 10, as expected; without it 0 of 10, as expected. But for another reason than I thought: I expected some racks and doors to fail with the repair. None did. All that was lost was lost in the food job.
- The rack with the repair: I expected 8 of 10. It was 5 of 10, because only 5 chains got there; there it was 5 of 5.

## What surprised me

- **The rack is not left half-way; the hand pulls it out again.** Replays of the six such chains of the first experiment showed that in 5 the rack was fully in, and then came out while the hand went back ([first chain](first_chain.md)). With the repair this did not happen in 5 of 5 pushes. But the repair only avoids the situation. The robot still would not notice.
- **The repair also helps the knob.** Turning the oven on took 27 s in the simulation with it, on each of the 5 seeds, and 89 to 462 s without.
- **The solid door does part of the rack's job.** On seeds 42, 44 and 49 the closing door pushed the rack further in, to about 12 cm out. There the door shuts and the rack still counts as not in.

## Damage and time

No damage in any of the 20 runs. The strongest press on the food was 78 N. The five complete chains took 136 to 141 s in the simulation and 5 to 6 minutes of computing. The five chains without the repair that got past the food took 209 to 573 s, and 8 to 22 minutes.

## Limits

- Only 5 seeds tell with and without apart. The seeds change the food and small distances; it is one kitchen, one oven, one robot.
- The repair changes two things at once, the torso and the gripper. Which of them helps was not tested apart.
- It works because every job was built to begin from this posture. It says nothing about jobs that need something else, such as holding a thing between two jobs.
- It does nothing about the food job, which now loses half of the chains.
- The robot is told every position by the simulation, as described for the [first chain](first_chain.md). While it moves, the place of the rack reaches it late; after a job it is exact.

The raw reports are on the branch [experiment/oven-chain-runs](https://github.com/AbdelrhmanBassiouny/cognitive_robot_abstract_machine/tree/experiment/oven-chain-runs), in `start_posture/`.
