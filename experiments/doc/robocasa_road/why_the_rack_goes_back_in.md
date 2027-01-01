# Why does the rack go back in while the robot pulls it out?

# Results

**Two causes together, and both are needed.** The plan tells the robot too much, in two places:

1. **The recipe of the pull.** It fixes how steep the hand is at each moment, and holds first the base and then the arm stiff. Told to turn steeper, the wrist meets the oven's front and pushes against it with 363 to 559 N, and the rack goes back by 3 to 12 cm.
2. **The fixed way back.** With the rack out and the hand off it, the robot must back away another 30 cm. On three seeds the kitchen island already stood behind it, and it pushed the island with up to 906 N until the plan gave up. On a fourth, the hand got stuck on the open door.

| Seeds 60 to 64, one run each | Done | RoboCasa says the rack is out | Arm on the oven's front |
| --- | --- | --- | --- |
| As it is | 0 of 5 | 0 of 5 | 363 to 559 N |
| New pull: only the bar's path is told | 1 of 5 | 5 of 5 | 0 N |
| New way back: only as far as there is room | 0 of 5 | 0 of 5 | 363 to 559 N |
| **Both** | **5 of 5** | **5 of 5** | **0 N** |

By the rule written before these last ten runs, both causes are shown.

**What did not help alone** (0 of 5 done each): leaving out the turns, letting the base move during them, taking the tray away. The grip is ruled out: the hand slid less than 1 cm on the bar.

**Which part of the recipe does the harm?** I put one old rule at a time back into the new pull. None of these twenty runs was done, but the way back spoils that count, so look at whether the rack came out:

| Put back | Rack out | What stopped it |
| --- | --- | --- |
| nothing | 5 of 5 | |
| the turns | 2 of 5 | the wrist on the oven's front, 338 to 537 N, in all five |
| the hand must keep 34 degrees | 0 of 5 | the hand on the open door, in all five |
| the arm held stiff after 15 cm | 3 of 5 | the forearm on the open door, in two |
| the hand may touch the door | 4 of 5 | the hand or the wrist on the door, in all five |

So no single old rule does it all. The robot works in a narrow gap: oven front above, open door below, island behind. The steepness that fits changes along the way: on seed 60 the hand went from 34 to 66 degrees by itself, at no cost to the path of the bar.

## Where I was wrong

- My first idea, one single cause, failed: 0 of 5 three times.
- For the new pull alone I expected 4 of 5 done and got 1. By my rule the idea was then *wrong*, and it was: it missed the second cause.
- *No turn* I expected on 3 of 5, and it was 0.

## Limits

- One kitchen, one robot, one simulator. The seeds move the robot and the tray, not the oven.
- I picked the second and third round after seeing the one before. So the 5 of 5 shows the cause, not how good the repair is. New seeds tell that, in `pulling_the_rack_along_its_path.md` on the next branch.
- I chose "is the rack out?" for the second table after the first three runs of that round.
- The hand still presses the open door while it lets go of the bar, by up to 207 N, before and after the change.

## Run it again

Reports, logs, versions and scripts are on the branch `experiment/rack-pull-cause-runs`. One run: `bin/one.sh CHECKOUT FOLDER VARIANT SEED`, where the variant is a name in `bin/variants.py`, such as `as_it_is`, `whole_body` (the new pull), `old_room` (the new way back) or `path_room` (both).

# The measure

Written and pushed before the first counted run.

## What the old recordings already say

The pull is a fixed list of steps. The hand takes the bar at 34 degrees below the horizontal and pulls 6.4 cm. Then it is *told* to turn to 66 degrees without moving the bar, pulls 7.1 cm, is told to turn to 90 degrees, pulls 1.5 cm, and then the base pulls the rest. While it turns, the base is told to stand still.

- In the ten failed pulls the rack goes back during these turns, both from fully in and from half out.
- The robot stood in quite different places (up to 40 cm apart) and failed in the same way. This speaks against the **standing place** as the cause, so I do not test it.
- One new run on seed 90, not counted, compared where the robot's controller has the hand with where the physics has it. They agree within 2 mm. So the arm does follow its orders, and a slow or weak arm is not the cause.

## The possible causes

Each could be wrong. Each test changes one thing and nothing else.

| | Possible cause | Test | It is ruled out if |
| --- | --- | --- | --- |
| **T** | The **turn**: a steeper hand brings the wrist to the oven's front, which then stops the hand | *No turn*: the same steps, but the hand stays at 34 degrees | at most 1 of 5 is done |
| **B** | The **base** standing still during the turn: the arm alone cannot turn the hand and keep the bar in place | *Base free*: the same turns, but the base may move during them | at most 1 of 5 is done |
| **O** | The **tray** on the rack is in the way of the hand | *No tray*: the tray lies on the floor | at most 1 of 5 is done |
| **G** | The **grip** slips, or lets the hand turn about the bar by itself | No extra run: read from the five unchanged runs | before the wrist first touches the oven, the hand keeps within 5 degrees of a tilt it was told or is on the way to, and slides less than 2 cm against the bar |

## The runs

Seeds 60 to 64, rack fully in, door open, one run each: *as it is*, *no turn*, *base free*, *no tray*. That is 20 runs, all on one machine, three at a time, PandaOmron, layout 2, style 1, MuJoCo physics, collision avoidance on, 45 minutes of computing time at most.

**Done** means RoboCasa's check says yes *and* the plan ended without an error. Every run counts once. Only a run the machine itself stops is repeated, and that is written down.

## The rule

- I name something **the cause** only if changing it alone gives at least 4 of 5, and *as it is* gives at most 1 of 5.
- 2 or 3 of 5: it is **part of the cause**. Then the best two changes are run together on the same seeds.
- If no change gives 2 or more, no cause is shown, and I say so.
- Written down beside it: the furthest the rack went back during the pull, and the hardest press of the arm on the oven's front.

## What I expect

*As it is* 0 of 5. *No turn* 3 of 5 (1 to 5): the turn may have been put in because there is little room between oven and kitchen island, so without it the robot may run out of room. *Base free* 1 of 5. *No tray* 0 of 5. Grip ruled out.

## Added after the first 20 runs, before any run of the second round

None of the three changes alone gave even one finished pull (0 of 5 each, as is *as it is*). By the rule above, **no single cause is shown.** But my yes-or-no measure hid something. Without the turn the arm never touched the oven's front (0 N on all five, against 363 to 559 N). It then failed elsewhere: the forearm lay on the open door, or the base met the kitchen island behind it.

New idea: **the plan prescribes too much.** To pull a rack, only the path of the bar is needed. The plan also fixes how steep the hand is at each moment, and it holds the arm stiff for the last stretch. Between the oven's front above, the open door below and the island behind, such a fixed recipe does not fit.

To test it I start from a pull that prescribes only the path of the bar, and put back one old rule at a time. In *bar's path only* the whole body moves, the hand would like to keep its tilt but gives way where the robot would touch something, and the hand stays off the door.

| Name | What is put back | I expect |
| --- | --- | --- |
| **P** bar's path only | nothing | 4 of 5 |
| **P + turns** | after 6.4 cm the hand is told to turn to 66 and then to 90 degrees, the base standing still | 1 of 5 |
| **P + strict tilt** | the hand must keep its 34 degrees, also where the robot then touches something | 1 of 5 |
| **P + stiff arm** | after 15 cm the arm is held stiff and only the base pulls | 1 of 5 |
| **P + door allowed** | the hand may touch the door, so nothing keeps it away | 3 of 5 |

- Seeds 60 to 64 again, one run each, 25 runs. They are now known seeds, so they show the cause, not how good the repair is. That is counted on new seeds afterwards.
- **A rule is a cause** if P is done on at least 4 of 5 and putting the rule back alone brings it to 1 of 5 or fewer. With 2 or 3 of 5 it plays a part. With 4 or 5 it does not matter.
- **The idea is wrong** if P is done on 3 of 5 or fewer.
- Tried before, not counted: P and a version with the tilt fully free, on seeds 90 and 91. P was done on both, the other on one.

## Added during the second round, before any run of the third

The first three runs of **P** already break my rule: all three count as *not done*. But they are not what I thought of. The rack came fully out, RoboCasa's check says yes, and the arm pressed 0 N on the oven's front. The plan then failed in its **last step**: with its hand off the rack, the robot is told to back away another 30 cm. The base already stood against the kitchen island and pushed it with about 700 N until the plan gave up.

So there may be **two separate causes**: the recipe of the pull, and a fixed way back that does not ask whether there is room.

Third round, seeds 60 to 64 again, one run each, 10 runs:

| Name | What changes | I expect |
| --- | --- | --- |
| **P + room** | P, and the robot backs away only as far as it can without touching anything | 4 of 5 |
| **Old pull + room** | the old pull with the new way back | 0 of 5 |

- **Both causes are shown, and both are needed**, if *P* alone and *old pull + room* are each done on at most 1 of 5, and *P + room* on at least 4.
- **I am wrong** if *P + room* is done on 3 or fewer.
- The second round still runs to its end. Since P itself stumbles over the last step, I judge its put-back rules by a weaker sign as well: does RoboCasa's check say the rack is out? I chose that sign after seeing the first three runs, so it counts for less.
