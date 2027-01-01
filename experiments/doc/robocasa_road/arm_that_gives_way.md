# An arm that gives way when it feels a press

**In short.** When the robot pulls the oven rack out, its palm no longer leans on the door for up to a minute.
Short knocks of the arm on the door, at most 0.1 s, stay in half of the runs. The same code also helps when
pushing the rack in. The step that opens the oven door first never ended with it; that is repaired (see below). It
is off unless asked for (`--arm-gives-way`).

## Why the robot pressed

A servo pushes harder the further its set point is ahead of the joint. While something blocks the arm,
every tick moves the set point on, so the push is stored. When the hand lets go of the rack, the stored push
turns the palm into the door. One wrist motor pushed at its limit for 23 to 123 s.

## What the arm does now

Before every tick it works out the press on its hand from the torques of its joints. Above 70 N it eases all arm joints
together until the press is back at 70 N. 70 N is what one of the robot's own fingers can press with for long. No
number comes from the oven. The simulator's contacts are used only to measure.

## Pulling the rack out: ten new seeds each way

The plan was committed before the first counted run. The rack was out in all 40 runs, and nothing fell.

| | as it is | forget the stored push once | arm gives way | both |
| --- | --- | --- | --- | --- |
| hardest press on the door, median / worst | 172 / 280 N | 157 / 439 N | 100 / 237 N | 137 / 224 N |
| runs above 100 N on the door | 10 | 7 | 5 | 5 |
| runs above 70 N on the door for over 1 s | 4 | 4 | 0 | 0 |
| longest time above 70 N on the door | 60.9 s | 76.0 s | 0.1 s | 0.1 s |
| palm above 70 N while letting go | 8 | 4 | 0 | 0 |
| net force on the rack, median / worst | 184 / 364 N | 192 / 498 N | 150 / 189 N | 147 / 191 N |
| done without an error | 10 | 8 | 10 | 10 |
| time of the job, median | 74 s | 76 s | 61 s | 60 s |

**What we expected and got wrong.** With the arm that gives way we expected at most 2 runs above 100 N on the door; it was 5.
For forgetting the stored push we expected at most 3 palm presses; it was 4. None of the three results that
would have proved the idea wrong happened in this job.

**The knocks.** All door presses left come from link 6 of the arm, during the pull. Just before each, the base drove
back towards the oven. We took that for the cause and tested it: without that driving, the knock came in 5 of 5
runs. So the guess was wrong, and the cause is not known.

## The same code and number in two other jobs

Seeds 120 to 124. The five runs are nearly the same here, so they count as little more than one.

| | as it is | arm gives way |
| --- | --- | --- |
| push the rack in: without an error | 5 of 5 | 5 of 5 |
| push the rack in: net force on the rack, median | 365 N | 281 N |
| open the door: door open | 5 of 5 | 5 of 5 |
| open the door: without an error | 5 of 5 | **0 of 5** |
| open the door: net force on the handle, median | 275 N | 129 N |

The door is open and at its end stop, but the step still asks for an exact pose of the hand behind it. An arm
that gives way never gets there, and the step fails. A step must be able to take "it does not go further" as
its answer. We did not change the code to rescue this result.

### The repair of that step

The step is now done once the hinge is at its end stop and the hand gets no closer. A door blocked half way showed
an older fault: the hand slipped off, and the step still said "done", because it read the hinge from the
controller's own belief. It now reads the hinge where the simulation measures it.

Five stands of the robot each (up to 7 cm and 0.1 rad apart), plan committed before:

| | as it is | arm gives way |
| --- | --- | --- |
| free door: open, no error | 5 of 5 | 5 of 5 |
| free door: net force on the door, median | 230 N | 141 N |
| blocked half way: fails and says "stands at 0.525, not at its goal 1.050" | 5 of 5 | 5 of 5 |
| blocked half way: net force on the door, median | 389 N | 350 N |

Pulling the rack out with the arm that gives way still works, 3 of 3. We expected the giving arm to press less on
the blocked door; the difference is too small to say so. The press there is one knock of 0.1 to 0.2 s that
throws the hand off the handle, too short for the arm to act. The failure is said 5 s later.

## Limits

- 70 N is not a cap. The base and the lift do not give way and push through the arm: 281 N when pushing the rack in.
- The arm feels its hand. A press nearer to the base is felt too weakly.
- It looks every 20 ms, so a knock is over before it can act.
- Speeding up the arm feels like a small press too.
- The simulated arm is free of friction errors and noise in its torques. A real one is not.
- The same seed is not the same run twice: seed 123 as it is pressed the door with 175, 201 and 431 N in three
  runs. Take the worst of ten as a rough number.
- **It cannot feel a force that cancels inside the hand.** While the door swings, one fingertip presses on the handle with 300 to
  2845 N, in all 30 door runs, before and after the repair. At that moment the net force of the whole hand, which is all
  the arm feels, is 24 to 302 N, or about 660 N in three knocks on the blocked door.
  The fingers slide 2 mm along the bar and one tip catches on a small side step between two pieces of the handle: the
  bar pushes it out, friction holds it in. The hand does turn with the handle, and the two fingers squeeze each other
  with only 91 to 200 N. Finger motors at 20 instead of 70 N bring 901 N down to 500 N, but the catch stays (one run).
  That a smooth bar or less friction removes it, and that a real pad would slip or give, are guesses. Not repaired.
- One kitchen, one oven, one robot.

An arm that gives way is known practice: Jain and Kemp (2010) opened doors and drawers they had no model of with a
limit on the force, in 37 of 40 trials.

## Thoughts for the next step: a memory (not built)

**What to keep.** Not "this door needs 60 N", but how things hang together, with how sure we are:

- what was seen (door or rack, size, handle, hinge side) and felt (how the force grows along the way);
- what was done (where to hold, which way to pull, how fast, when to let go);
- what came of it (moved, stuck, slipped, knocked).

Then for an unseen door the robot can ask "how hard should this feel, if all is well?" and "what should I do
so that it most likely works?". A force outside what it expects means stuck or blocked. Little
experience gives a wide answer, so it goes gently and learns most there. Every try, failed or not, is added.

**What can be used from `grasp_learning`.** It already keeps every try with its starting world (`GraspDatabase`),
learns how choices and results hang together as a probability model (`GraspModelLearner`), picks
what most likely works (`GraspSelection`), mixes in random tries, and knows when to stop (`policy_iteration`,
`ConvergenceMeter`). Missing: what is felt *during* a motion, since today one try is one set of numbers and one result;
and learning across kinds of things, since today there is one model for each category.

**Fair rivals, with the same number of tries:** no memory (this arm alone); the nearest stored try; plain tuning of the same
numbers; and the expected force learned from other doors, as in Jain and Kemp (2013). The test is on doors and racks that were never
tried. If the memory does not beat the nearest stored try there, it has only memorised.

## Evidence

Branch `experiment/arm-that-gives-way-runs`, folder `arm_that_gives_way_runs`: the plan, every run, two films,
and `analysis.yaml` with each cause we thought of and how it was tested.
