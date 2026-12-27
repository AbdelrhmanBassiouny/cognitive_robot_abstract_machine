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
