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

# Results

Run on 26 December 2026, after the measure was pushed, at commit `beceae7e2`. No value was changed in between.

**Each job alone: done 20 of 20 times by RoboCasa's check, and 19 of 20 by the rule written above, which also counts a plan that raises an error as a failure (rack in, seed 1). The whole chain: done 0 of 15 times, by both.**

| Done at its turn | Alone, seeds 0–4 | In a row, 0–4 | With folding, 0–4 | Fresh seeds, 30–34 |
| --- | --- | --- | --- | --- |
| Food onto the tray | 5 of 5 | 5 of 5 | 5 of 5 | 5 of 5 |
| Rack in | 5 of 5 | 3 of 5 | 2 of 5 | 1 of 5 |
| Door shut | 5 of 5 | 2 of 5 | 2 of 5 | 3 of 5 |
| Oven on | 5 of 5 | 2 of 5 | 3 of 5 | 3 of 5 |
| **Whole chain** | | **0 of 5** | **0 of 5** | **0 of 5** |

Jobs that were never reached count as not done. The table goes by RoboCasa's check alone. The written rule is stricter: a plan that raises an error is a failure, also when the check says yes. It makes no difference for the chains: they are 0 of 15 either way.

"y" is done, "n" is not done, "!" means the plan raised an error, "–" is never reached.

| Run | Food | Rack | Door | On | All four asked again at the end |
| --- | --- | --- | --- | --- | --- |
| In a row, 0 (corn) | y | y! | – | – | n y n n |
| In a row, 1 (steak) | y | y | y | y | y y **n** y |
| In a row, 2 (corn) | y | y! | – | – | n y n n |
| In a row, 3 (eggplant) | y | n | y | y! | y n **n** y |
| In a row, 4 (eggplant) | y | n! | – | – | y n n n |
| Folding, 0 | y | y! | – | – | y y n n |
| Folding, 1 | y | y | **n** | y | y y y y |
| Folding, 2 | y | n | y | y | y n y y |
| Folding, 3 | y | n! | – | – | y n n n |
| Folding, 4 | y | n | y | y | y n y y |
| Fresh, 30 (fish) | y | n! | – | – | n n n n |
| Fresh, 31 (corn) | y | n | y | y | y n y y |
| Fresh, 32 (sweet potato) | y | y! | – | – | n y n n |
| Fresh, 33 (sweet potato) | y | n | y | y! | y n y y |
| Fresh, 34 (fish) | y | n | y | y | y n y y |

The food check also asks that the hand is at least 25 cm away from the food. In the replay of seed 0 the "n" at the end came from that alone: the hand had stopped 16 cm away, and the food lay well on the tray. I did not replay the other three.

## What went wrong

**1. The rack: pushed from the wrong place (13 of 15 chains).** 6 times it ended about half-way out and the robot noticed nothing. 3 times it stopped with an error. 4 times it was in, but then the arm brushed the rack or the hand got stuck, and the error ended the chain. Only 2 pushes were clean.

*Corrected on 27 December:* before, I wrote that the rack "stopped" half-way. That was wrong. I replayed the food and the rack of all 6 and read the rack's place from the physics. In 5 of the 6 the rack got fully in, and then came out again by 16 to 20 cm while the hand went back. On seed 2, where I could compare them, rack and hand moved at the same speed, 4 cm a second. So the hand draws the rack out. In the sixth (fresh, 31) the rack stayed in this time, unlike in the counted run.

The cause, found by replaying:
- After the food the robot's torso is still raised, by 11 cm on seed 2 and 29 cm on seed 3. Folding the arm does not lower it.
- With the torso up, a standing place 10 cm nearer to the oven counts as free. Alone, that place counts as too tight, and the robot stands further back. The push was built for that further place.
- Test: the push alone on seed 0, but from the nearer place, also leaves the rack 18 cm out, without an error.
- Test the other way round: the chain with folding on seed 2, but pushing from the further place. All four jobs were done, at their turn and at the end. In the counted run the rack ended half-way out. These two tests are one run each and are not counted. They do not show how often the change would help.

**2. Turning the oven on opened the door again (both chains in a row that got that far).** On seed 1 each job was done at its turn. Only the question at the end shows that the oven is on with its door wide open. It did not happen in the six runs with folding that got that far. How the arm catches the door was not looked into.

**3. The door stayed 1.3° open (folding, seed 1).** Nothing blocked it in the replay. Turning the knob then closed it by chance.

**4. The knob needed many tries.** Alone it took 23 s in the simulation. In the chains it took 52 to 756 s, and one run gave up after 50 tries, although the knob had been turned far enough. In another (in a row, 3) the arm could not fold back afterwards.

## Damage

3 marks in 2 of 15 chains, all for a press above 100 N. No food fell and nothing tipped over. Alone there was none.

| Run | What | Press |
| --- | --- | --- |
| In a row, 1 | tray, by the rack, during the push | 118 N |
| Fresh, 30 | food, by a fingertip, while it was moved | 100.2 N, just above the limit |
| Fresh, 30 | tray, by the rack, during the push | 290 N |

An ordinary grip on the food pressed it with 61 to 78 N, so real soft food may already suffer from that. **Damage to the kitchen itself is not measured.** In the replay of seed 3 the hand ended up wedged against the fridge with 110 N, and the report does not show that.

## Time

The four jobs alone add up to 130 s in the simulation and about 5 minutes of computing. The chains that reached the last job took 162 to 865 s, and 6 to 34 minutes of computing.

## A fault in our simulation

**The oven door shuts straight through a rack that sticks out.** When the handle is split off the door, the door gets new solid parts made from its look, and the glass is left out. In RoboCasa's own model the door is one solid plate, and the rack hits it. So the 6 times "door shut: y" after "rack: n" would not be possible in a real kitchen. This makes the chains look better than they are. It does not change the 0 of 15. Pull request #757 repairs it; the runs here were made before that.

## What the simulation tells the robot

In a real kitchen the robot would have to see or feel all of this:

- where the food, the plate, the tray, the rack's bar, the door's handle and the knob are, and their exact shape
- how far the rack is in, how far the door is open, and how far the knob is turned
- which places to stand are free
- what is oven, tray and food in the first place

It also uses none of it to check its own work: it did not notice the 6 racks left half-way, although it is told where the rack is.

## Limits

- One kitchen, one oven, one robot. The seeds change the food and small distances, so the 15 chains are much alike and mostly show one fault.
- The first job repeats exactly. Later jobs repeat closely but not exactly, so a replay can end a little differently from the counted run. The causes above come from replays.
- One run (fresh, 33) was stopped by the machine for lack of memory, because replays ran beside it, and was repeated once.
- Seeds 30 to 34 had food that worked 5 of 5 times. On the four seeds tried while building this (10, 11, 13, 14) it worked on only 1. So 15 of 15 is probably too good.

### Raw reports and recordings

The branch [experiment/oven-chain-runs](https://github.com/AbdelrhmanBassiouny/cognitive_robot_abstract_machine/tree/experiment/oven-chain-runs) holds the reports of all counted runs as they were written, and silent recordings of replays, each with a text file that says what happens when.

## What this points to

- **Skills that work alone do not add up.** Each was built and tested from one tidy start. What a job leaves behind (a raised torso, an outstretched arm) is part of its result, and nothing states it or checks it.
- **"Done" at one moment is not enough.** A later job can undo an earlier one.
- **The robot does not check its own work**, even when it could.
