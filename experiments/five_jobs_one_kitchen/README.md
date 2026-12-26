# Five jobs, one kitchen

**Can five household jobs be done one after the other in one simulated kitchen, without a reset, and can we tell after each job whether it is done, what is damaged, what else changed, and whether that hurts a later job?**

This is a small free check with a hard limit: at most one week of simulator work, no language model, no planner, no robot learning. It is there to find out whether a longer study with a real robot program can be done at all.

## Result

**Yes, it can be done.** In 24 kitchens, five jobs each were done one after the other without a reset: 118 of 120 jobs were accepted by the benchmark's own checks, and in 23 of the 24 kitchens all five were still accepted at the end. **And we can tell after each job what is done, damaged and changed; but no job hurt a later one, so that part is only shown on faults made on purpose.**

**No robot did the jobs.** A stand-in that knows where everything is pulled each thing through real physics. How often it damages something says nothing about a robot.

| 24 kitchens, 120 jobs in chains, 120 alone | alone | in the chain | if the runs were independent, the true share in the chain lies between |
| --- | --- | --- | --- |
| done | 119 | 118 | 94 % and 99.8 % |
| damaged something | 3 | 3 | 0.5 % and 7 % |
| changed something else | 0 | 0 | 0 % and 3 % |
| a finished job undone by a later one | | 0 | 0 % and 3 % |
| hurt by an earlier job | | 0 | 0 % and 3 % |

Five jobs share a kitchen, so they are not independent, and the ranges are somewhat too narrow. `count.py` reports two unwanted changes alone; both are the drifting doors described below, not the job. With every threshold halved, damage in the chain rises to 10 of 120 and unwanted changes to 5; doubled, they are 1 and 0. In all three cases no later job was hurt.

### Every failure and every damage, looked at one by one

| kitchen | what happened | whose fault |
| --- | --- | --- |
| 106 | no free spot found in the sink for the first bowl; the second bowl was then put on it on the counter and tipped it over. Same alone | our stand-in |
| 107 | **an eggplant rolled off the counter to the floor when the corn beside it was taken**, was picked up from the floor and put on the cutting board. The check says done. Same alone | the job itself; the check does not mind |
| 119 | a bowl was squeezed into a narrow basin with 106 N. Same alone | our stand-in |
| 120 | the vegetables lay on the board, exactly where they lay when the job was done alone, but the check said "not done". After the next job it said "done", though nobody had touched them | the benchmark's check |

![Corn on the cutting board, an eggplant on the floor](results/eggplant_on_the_floor.jpg)

*Kitchen 107 in the middle of the job. At the end the eggplant lies on the board, and only the record of the fall shows that it had been on the floor.*

![Kitchen 120: five jobs before, after, and at the end](results/chain_120.jpg)

*Kitchen 120, one column a job in the order they were done: before its turn, after it, and when all five were over. [Kitchen 107](results/chain_107.jpg) in the same way.*

### What surprised us

- **A check looks at one instant.** Things at rest lose contact for moments in the simulator, so "lies on the board" can be false for a moment (kitchen 120). A check should be asked over a short time, not once.
- **Doors drift open by themselves.** In kitchen 124 two cabinet doors opened by 14 % and 16 % of their range over the chain, a little in every job and mostly below the threshold. Comparing only before and after each job misses such a drift; the start has to be compared too. A spoon (102) and a vegetable (108) also turned in kitchens where nothing happened.
- **A check does not ask where the board is.** `BreadAndCheese` is accepted with the cutting board on the floor (shown on purpose, practice seed 1).
- **The simulator's rays do not see fully transparent shapes**, and the shapes most things collide with are transparent. Whoever searches a free spot by rays puts things on top of others. `room.py` works around it.
- **The same seed gives the same kitchen if `PYTHONHASHSEED` is fixed**: kitchen 107 was opened again and every position was identical.

### What this cannot show

- How often a robot damages or changes something, or whether that hurts later jobs. In 120 jobs nothing was hurt, because the stand-in is careful and has no arm.
- Anything about doors, drawers, water, heat or spilling: such tasks were left out, or the benchmark does not have it.
- Whether the thresholds are right for real dishes. We chose them.
- More than these five tasks. In a practice run, five other tasks of the list could not be put into one kitchen after 50 tries.

### Not done, though planned

The careless series and the faults on purpose in three more kitchens were **not run**, to save computing. So the signs were tested on purpose in one practice kitchen only (7 of 7 seen, `results/planted_faults.json`). Eight chains were looked at by eye (101, 102, 106, 107, 108, 119, 120, 124); no picture contradicted the record, but the pictures are small and some things in them are hidden.

One kitchen with its chain and the jobs alone takes about 4 minutes and 3 GB of memory. The records are in `results/chains.tar.gz`, the counts in `results/counts.txt`.

## What a later run with a robot could use

- **Loading the shared kitchen into this repository's world.** `load_task_from_environment` of `semantic_digital_twin`'s RoboCasa loader takes an opened RoboCasa environment, and the shared kitchen is one. This was read, not tried. Its world has no robot, so one of ours can be put in. The poses then have to be copied back before the checks are asked, as the PR2 task below does for one thing.
- **A PR2 that brings a thing from the counter into the sink**, in full physics with friction grasps, on the branch `robocasa-experiments`, by Tom Schierenbeck (tomsch420) and AbdelrhmanBassiouny. By its own handover note the pick with collision avoidance still fails. It also keeps the convex shapes of 98 mugs, pots, pans and kettles with handles.
- **An HSR that does single RoboCasa tasks**, on the public fork of sorinar329, branch `hsr-robocasa-integration`, and **the diagnosis of failed plans** by Narenvasant. We were told of these and have not read the first ourselves. Its idea to replay the check over the whole run is the remedy for what happened in kitchen 120.
- All of these need ROS 2, which was not there where this check ran.

## Neighbours

None of the works we read does many jobs in one kitchen without a reset and counts damage. Some were read only from summaries.

- [OopsieVerse](https://arxiv.org/abs/2606.31993) counts damage in RoboCasa, one task at a time. We looked at its code and did not run it: it is tied to other versions of the simulator, knows a damage limit for a few named things and uses 0.5 N for all others, and names a licence (MIT) only in its package file. So we used simple signs of our own.
- [RoboCasa-Long](https://arxiv.org/abs/2611.00734), [LongAct](https://arxiv.org/abs/2605.14504), [WorldLines](https://arxiv.org/abs/2606.18847) and [RoboCasa-Mem](https://arxiv.org/abs/2611.06475) have long or several jobs, and no damage.

## How to run it

It needs RoboCasa 1.0.1 (commit `8471065f`), robosuite (commit `5ce6643f`), MuJoCo 3.3.1 and Python 3.11, in an environment of its own, and the folder [`../saying_what_we_mean/`](../saying_what_we_mean/) beside it.

```bash
export NUMBA_DISABLE_JIT=1 MUJOCO_GL=osmesa PYTHONHASHSEED=0
python run_chain.py 101 chains pictures          # one kitchen
python sheet.py chains/101.json pictures/101 sheet.jpg
python plant_faults.py 1 faults.json
tar -xzf results/chains.tar.gz && python count.py chains   # needs no simulator
python -m pytest --noconftest test                         # needs no simulator
```

Where the code departs from the rules of this repository: it cannot import `krrood`, since the simulator needs an environment of its own. So exceptions and `to_json` are written by hand, and there are changes of `sys.path`. A task's view of the kitchen passes on what it does not have with `__getattr__`, a missing spot is caught with `except`, and some methods take positional parameters.

---

# The plan

*Pushed before any counted run. Changes are marked as such.*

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

- **A second, careless series.** (Not run in the end.) The first four chains had no accident, since the stand-in looks for a free way. So question (d) would hardly be tested. The same 24 kitchens and orders are therefore run once more with a careless stand-in: it lifts a thing by only 5 cm and pulls it out, and in again, in a direction drawn by lot, through whatever is in the way. Everything else stays the same. This does not make it a robot. It asks: **when things do get knocked about, do the signs see it, and how often does it hurt a later job?**
- **Things that move by themselves.** In kitchen 102 a spoon kept creeping round although nothing happened. What is found on a thing that also moved in the idle kitchen is now counted apart.

## When to stop

- Chaining needs more than about a week of simulator work, or the simulator falls apart over a chain (things flying off, crashes, false alarms in a kitchen where nothing happens).
- For a **later** study with a real robot program: drop the direction if unwanted changes that hurt a later job occur in fewer than about 1 in 10 jobs, or if nearly all failures are failed grasps, our own bugs or faults of the benchmark. The records keep the reason for each failure so that this can be counted.

## Added on 26 December, before the two tests for a robot

The owner asked for two cheap tests that decide whether a robot can do two jobs in a row in such a kitchen. No robot runs in them. What would stop or change the direction, written down before the tests ran:

**Test 1: does the shared kitchen load through `load_task_from_environment` of `semantic_digital_twin`?** The kitchen of the five jobs is loaded and compared with the simulator.

| result | what follows |
| --- | --- |
| everything is there, every thing within 1 mm and 0.1°, every joint and its limits within 0.1 % of its range, and after copying the poses back all five checks give the same answers, in a fresh and in a finished kitchen | go on |
| something is missing or wrong, but a change in our own class or a small one in the loader mends it | go on, and name the change |
| the checks give other answers after the poses are copied back, and no small change mends it | **stop this way**: a robot in that world could not be judged by the benchmark. Only a robot inside the simulator itself would be left |

**Test 2: do `PickPlaceCounterToSink` and `PickPlaceSinkToCounter` fit into one kitchen?** 20 seeds (1 to 20), then the same with `PickPlaceCounterToStove` as a third job. A kitchen counts as open if the benchmark places everything within its 50 tries and none of the jobs is done at the start.

| of 20 seeds open | what follows |
| --- | --- |
| 10 or more | go on with this pair |
| 4 to 9 | go on, but only with chosen seeds, and say so |
| 3 or fewer | **change**: take another pair, or other settings of the kitchen |
