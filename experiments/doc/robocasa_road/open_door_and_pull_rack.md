# Opening the oven door, pulling the rack out, and where to stand

## Results

Run on 27 December 2026, after the measure below was pushed (`2817c29056`). No value was changed in between and no run was repeated.

| | Done by RoboCasa | Done by our rule |
| --- | --- | --- |
| **Door open**, seeds 60 to 69 | 10 of 10 | **10 of 10** (95 % interval 69 to 100 %) |
| **Rack out**, seeds 60 to 64 | 0 of 5 | **0 of 5** (0 to 52 %) |
| **Rack in after the food**, stand as it is | 0 of 5 | **0 of 5** |
| **Rack in after the food**, stand corrected | 4 of 5 | **4 of 5** |

- **The pull needs repair before the harder chain is worth running.** All five pulls failed in the same way, so seeds 65 to 69 were not run, as said before.
- **The stand matters, but whether it is the main cause stays open.** By the rule set before, one failure among seeds 42, 44 and 49 (it was 49) neither supports nor refutes the claim.
- Every kitchen could be built.

### Why the rack does not come out

| Seed | Furthest out, of 31.7 cm | At the end | The plan ended because | Tray pressed with |
| --- | --- | --- | --- | --- |
| 60 | 23.1 cm | 23.1 cm | the wrist touched the timer knob | under 100 N |
| 61 | 30.4 cm | 10.3 cm | the arm touched the rack, after the hand had pushed it back in | 263 N |
| 62 | 26.3 cm | 26.3 cm | the wrist touched the oven's front | 204 N |
| 63 | 29.1 cm | 18.8 cm | the arm touched the rack, after the hand had pushed it back in | under 100 N |
| 64 | 18.4 cm | 18.4 cm | the hand touched the tray | 196 N |

What the recordings share: the first 5 cm go well. Then the hand turns steeper about the bar, the wrist comes to lie against the oven's front, and from there the hand pushes the rack to and fro. On 61 and 63 it lost the bar and tried again. The robot noticed every failure: each plan ended with an error.

**Most likely cause:** the pull was built for another start. When RoboCasa itself asks for a pull, the rack already stands *half out* (15.8 cm). Here it starts fully in, so the hand has to turn right at the oven's front. I have not tested this.
**Smallest next test:** the same five seeds with the rack starting half out. If the pull then works, the first half is what is missing. If not, look at the tray, which RoboCasa's own job does not have.

The existing test of the pull (`test_the_panda_omron_pulls_the_oven_rack_out_in_physics`, half out, no tray) **fails on this machine too**, as in #755: the hand touches the door by 1.1 mm.

### The stand

The food job was done on 5 of the 10 seeds (40, 42, 43, 44, 49), the same five in both arms. Only these can be judged. On 41, 46, 47 and 48 the food was wider than the gripper opens, on 45 the base stopped getting nearer.

| Seed | Earlier record, as it is | Here, as it is | Here, corrected |
| --- | --- | --- | --- |
| 40 | in | 2.9 cm out | in |
| 42 | out | 18.5 cm out | in |
| 43 | in | 16.2 cm out | in |
| 44 | out | 18.5 cm out | in |
| 49 | out | 20.3 cm out | **17.7 cm out** |

- On this machine the correction wins 4 seeds and loses none (exact McNemar test, p = 0.13). Against the earlier records it wins 2 and loses none (p = 0.5).
- **The earlier records did not repeat** on seeds 40 and 43. The food job came out the same on every seed, the push did not. So the push is close to an edge, and small differences between machines decide it.
- The corrected robot stood about 5 cm further back when it took hold of the bar.
- **In all 10 pushes the rack got fully in.** In the 6 failures the hand then drew it out again: in the 5 far ones a finger still hung on the bar while the base backed away. The better stand makes this rarer. It does not remove it. The robot noticed none of the 6.

**Smallest next test:** seed 49, corrected, but stop backing away as soon as the rack moves with the hand by 1 cm, and open the hand again. The robot is told where the rack is.

### Damage

No loose thing fell or tipped over in any run. The tray was pressed with more than 100 N in 3 of the 5 pulls. When the door opens, a fingertip presses its handle with 940 to 1090 N for a moment, half-way down, in every run. That is far more than the grip itself (70 to 90 N) and would worry me on a real oven. The rack was pressed with up to 414 N by the fingers in the pulls and 358 N in the pushes. We have no limit for door and rack, so these do not count as damage.

### Against what I expected

Door: 8 expected, 10 found. Rack out: 5 expected, 0 found. Stand: 2 against 5 expected, 0 against 4 found.

### Limits

- One kitchen, one oven, one robot. The seeds change the food and small distances. The ten door runs are close to ten repeats.
- Five seeds are few for the stand.
- The robot is told every position by the simulation.
- Not tested: opening the door and pulling the rack in one run, the whole chain with the corrected stand, and the correction together with the return to the start posture.
- robosuite needs a small patch to start with MuJoCo 4. It is kept with the records. I do not know whether the earlier machine used the same one.

### To run it again

The records, the commands and the versions are on the branch [experiment/oven-door-and-rack-runs](https://github.com/AbdelrhmanBassiouny/cognitive_robot_abstract_machine/tree/experiment/oven-door-and-rack-runs/door_and_rack). "Corrected" is commit `7f2fe6a1a5`, all else `2817c29056`.

# The measure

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
