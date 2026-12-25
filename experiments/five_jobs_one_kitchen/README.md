# Five jobs, one kitchen

**Can five household jobs be done one after the other in one simulated kitchen, without a reset, and can we tell after each job whether it is done, what is damaged, what else changed, and whether that hurts a later job?**

This is a small free check with a hard limit: at most one week of simulator work, no language model, no planner, no robot learning. It is there to find out whether a longer study with a real robot program can be done at all.

*This page is the plan. It was pushed before any counted run. Results come below it, and changes to the plan are marked as such.*

## Known before the counted runs

- **One kitchen can hold five jobs.** The benchmark is [RoboCasa](https://robocasa.ai) 1.0.1. `shared_kitchen.py` opens one kitchen, lets every task put its own things into it by its own setup, and asks every task's own, unchanged check. On three practice kitchens (seeds 1 to 3) all five checks ran, all said "not done" at the start, and each said "done" after its job.
- **The signs see faults made on purpose** (`plant_faults.py`, practice seed 1): a plate dropped, tipped, pushed 6 cm, turned or pressed with 150 N, and a door left 30 % open: 7 of 7 seen. A job hurt on purpose (its plate thrown on the floor) was reported as hurt, and as mended once the plate was put back.
- The practice seeds are not counted.

## The jobs, drawn by lot

1. RoboCasa has 353 task classes with a check of their own. 56 of them name no door, drawer, knob, lever, water or other thing to operate in their source.
2. These 56 were sorted by name and shuffled once by `random.Random(20261225)`.
3. Going down that list, a task is left out if its check does not fit its instruction, if it asks for something other than putting things somewhere, or if it needs furniture that few kitchens have. The first five that are left are taken.

| lot | task | |
| --- | --- | --- |
| 1 | `PickPlaceCoffee` | taken: "Pick the mug from under the coffee machine dispenser and place it on the counter." |
| 2 | `ClearCuttingBoard` | taken: "Clear the non-vegetable object off the cutting board and place the vegetables onto it." |
| 3 | `DivideBasins` | left out: needs a sink with two basins |
| 4 | `OrganizeMeasuringCups` | left out: asks for turning things |
| 5 | `AlignSilverware` | taken: "Take the fork and place it on the left side of the plate. Then take the spoon and place it on the right side of the plate. ..." |
| 6 | `StackBowlsInSink` | taken: "Stack the bowls in the sink." |
| 7 | `BreadAndCheese` | taken: "Place the bread and cheese on the cutting board." |

## What does the jobs

**Not a robot.** The robot stands 30 m outside the room and does nothing. A thing is pulled by a force of at most 20 N beyond its weight: up, sideways out over the open floor, then in again and down to its target, at 0.25 m/s and 0.12 m/s when it is set down. Everything it touches is pushed by the real physics. The trip through the room is skipped. Spots are drawn among the free ones, by a program that knows where everything is.

So this **cannot show** how often a robot drops, knocks over or breaks something: there is no hand, no arm that sweeps over the counter, no wrong perception, and every check that asks for the hand to be far away passes by itself. **The rates of damage and of unwanted changes found here say nothing about a robot's rates.** What it can show: whether the kitchen, the checks and the signs stay usable over a chain, and whether jobs get in each other's way when each is done carefully.

## What counts

Measured at every step of the physics (2 ms), compared before and after each job (`signs.py`):

| | from |
| --- | --- |
| **done** | the task's own check, asked of all five tasks after every job |
| **damage**: on the floor | lowest point below 10 cm |
| damage: fell | 20 cm through free air |
| damage: pressed hard | 100 N, averaged over 10 ms |
| damage: tipped over | a standing thing (dish, drink, packet) tilted by 45° |
| **unwanted change**: moved | 5 cm, a thing the job did not name |
| unwanted change: turned | 30° |
| unwanted change: came out of its container | moved, and no longer lies in it |
| unwanted change: furniture | a door, drawer or knob moved by 5 % of its range |

Known limits of these signs: they are chosen by us, not measured on real dishes. Nothing can spill, since the benchmark has no liquids. The force between things that were put into one another on purpose is not counted: nested bowls wedge in the simulator and press with hundreds of newtons at rest. All counts are repeated with every threshold halved and doubled.

**Hurts a later job**: the job is done from the fresh start, but not in the chain. Then it is repeated five times from each of the two states, with other spots. It counts as hurt if it is done at most once in the chain's state and at least four times alone. Then everything that was damaged or changed unwantedly is put back, and the job is repeated: if it now succeeds, the damage or the unwanted change was the reason, and otherwise the wanted result of an earlier job was.
**Undone**: a job that was done is no longer done after a later job.

## The counted runs

24 kitchens, seeds 101 to 124, one chain each, with the order of the five jobs drawn by lot from the seed. In each kitchen, from the same saved state:

1. 10 seconds in which nothing happens (false alarms),
2. each job alone from the fresh start,
3. the chain, without a reset,
4. the repetitions above where they are needed.

A kitchen that cannot be opened is replaced by the next number (125, ...) and listed. A crash of the simulator is counted, not replaced. The faults on purpose are made in three more kitchens (seeds 201 to 203). Every start is written down in full (every thing with its model, every position), since the same seed can give other things when Python orders its sets differently; `PYTHONHASHSEED=0` is set for that reason. Pictures are drawn before and after each job, and at least six chains are looked at by eye.

### Added while the counted runs were going on, after 4 of 24 chains

- **A second, careless series.** The first four chains had no accident, since the stand-in looks for a free way. So question (d) would hardly be tested. The same 24 kitchens and orders are therefore run once more with a careless stand-in: it lifts a thing by only 5 cm and pulls it out, and in again, in a direction drawn by lot, through whatever is in the way. Everything else stays the same. This does not make it a robot. It asks: **when things do get knocked about, do the signs see it, and how often does it hurt a later job?**
- **Things that move by themselves.** In kitchen 102 a spoon kept creeping round although nothing happened. What is found on a thing that also moved in the idle kitchen is now counted apart.

## When to stop

- Chaining needs more than about a week of simulator work, or the simulator falls apart over a chain (things flying off, crashes, false alarms in a kitchen where nothing happens).
- For a **later** study with a real robot program: drop the direction if unwanted changes that hurt a later job occur in fewer than about 1 in 10 jobs, or if nearly all failures are failed grasps, our own bugs or faults of the benchmark. The records keep the reason for each failure so that this can be counted.
