# The first oven chain: measure

Written and pushed before the first counted run.

## What is run

One kitchen, one robot, four jobs in this order. The oven door starts open and the rack starts out, with the tray on it.

1. **Food onto the tray** (`PickPlaceCounterToOven`)
2. **Rack in** (`SlideOvenRack`)
3. **Door shut** (`CloseOven`)
4. **Oven on** (`PreheatOven`)

Setting: PandaOmron, layout 2, style 1, MuJoCo physics, collision avoidance on. The door's handle is a part of its own in every run.

| Name | What it is | Seeds |
| --- | --- | --- |
| **In a row** | the four jobs as they are, one after another | 0 to 4 |
| **With folding** | the same, but the robot folds its arm before jobs 2, 3 and 4 | 0 to 4 |
| **Alone** | each job by itself. The kitchen starts as the jobs before it should leave it. Only the tray is still empty, because the food stays on the counter | 0 to 4 |
| **Fresh seeds** | with folding | 30 to 34 |

Why the fresh seeds: moving the food was already known to work on seeds 0 to 4. On the seeds tried while building this it failed on 2 of 3. So seeds 0 to 4 alone would make the chain look better than it is. Nobody has run seeds 30 to 34.

## What counts

- **A job is done** when RoboCasa's own check for that job says so, one simulated second after the robot has finished.
- **A chain is done** when every job was done at its turn *and* all four checks still say so at the end.
- **A failure** is everything else: a check that says no, a plan that raises an error, a crash, or 45 minutes of computing time. A plan that raises ends the chain, and the jobs after it count as not done. A job whose check says no does not end it.
- **Each run counts once.** Only a run that the machine itself stops, for example for lack of memory, is repeated, and that is written down.
- No value is changed until all runs are done. The cause of a failure is written down before anything is changed.

## What is written down beside it

Damage never changes whether a job is done.

- **Damage** to the food, its plate and the tray. The limits are those of `DamageLimits`: lying lower than 0.10 m above the floor, falling more than 0.20 m, a press of more than 100 N, or, for plate and tray, a tilt of more than 45°. These are chosen limits. They were not measured on real food or plates.
- **Other things that moved:** every joint of the kitchen that moved by 2 % of its travel or more. The toaster's lever and one part of the fridge (`Handle001`) do this by themselves, also while the robot stands still for a minute. They are left out.
- **Time** in the simulation and time to compute.

## What was tried before, on seeds that are not counted

- Seed 10: the hand stopped short while it carried a fish. The same job alone, in its old setup, fails the same way.
- Seed 13: the broccoli is wider than the gripper opens.
- Seed 11: in a row, the food and the rack worked, and then shutting the door failed. The push had left the arm stretched out, and shutting the door expects a folded arm. Shutting the door alone worked. With folding, jobs 2 to 4 worked. This is why there are two versions of the chain.
