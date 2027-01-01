# The whole oven job, from a closed oven: how often does it work?

# The measure

Written and pushed before the first run.

## What is run

One kitchen, one robot, six jobs in this order. The oven starts **closed, with the rack in** and the tray on it: door open, rack out, food onto the tray, rack in, door shut, oven on. Nobody has run them in one go.

- The code is that of pull request #765, unchanged: the new pull, the corrected stand, the repair that keeps the rack in, and the return to the start posture before each job but the first.
- PandaOmron, layout 2, style 1, MuJoCo physics, collision avoidance on, 45 minutes of computing time at most, three runs at a time.
- **Set A:** seeds 40, 42, 43, 44, 49. They were chosen because the food can be picked there, so they make the chain look better than it is.
- **Set B:** seeds 100 to 109, never run as a chain, taken as they come. This is the honest rate. (One rack push was tried on seed 101 before.)
- The two sets are never added up.

## What counts as done

- **A job** is done when RoboCasa's check says yes one simulated second after the robot has finished, *and* the plan ended without an error.
- **The whole** is done when all six jobs were done at their turn *and* at the end the food is still on the tray, the rack in, the door shut and the oven on.
- A plan that raises an error ends the chain. Jobs never reached count as not done for the whole; for a job's own rate I also give "of those reached".
- A check that says no without an error does not end the chain. This is a **silent failure**. So is an earlier result that a later job destroys without an error.
- Every run counts once. Only a run the machine itself stops is repeated, and that is written down. Nothing that fails is repaired.

Also written down: the hardest press on door, rack and tray, anything that fell, how far rack and door moved when they should not, simulated and computing time.

## What I expect

"Single job" is what was counted before: door 10 of 10, rack out 9 of 10, and the last three jobs 5 of 5 with the return. For the food it is 5 of 10 on seeds taken as they come, and 5 of 5 on set A, which was chosen for it.

| | Single job, A | My guess, A | Single job, B | My guess, B |
| --- | --- | --- | --- | --- |
| Door open | 100 % | 5 of 5 | 100 % | 10 of 10 |
| Rack out, of those reached | 90 % | 4 of 5 | 90 % | 8 of 10 |
| Food, of those reached | 100 % | 4 of 4 | 50 % | 4 of 8 |
| Rack in, of those reached | 100 % | 3 of 4 | 100 % | 3 of 4 |
| Door shut, of those reached | 100 % | 3 of 3 | 100 % | 3 of 3 |
| Oven on, of those reached | 100 % | 3 of 3 | 100 % | 3 of 3 |
| **Whole chain** | **90 %, 4.5 of 5** | **3 of 5 (1 to 5)** | **45 %, 4.5 of 10** | **3 of 10 (1 to 5)** |

I guess lower than the product because rack and tray now stand where the robot left them, not where the simulation put them, and the robot starts each job from another place.

**What would surprise me:**

- the door not opening in any run, or more than 2 racks failing to come out in B;
- a whole chain that does better than the product;
- a later job pulling the door up, or the rack sliding back far enough to fail its check;
- any loose thing falling;
- no silent failure at all in 15 runs.

With so few runs, only a large gap between product and chain means anything: 5 of 5 still allows a true rate of 48 %.

## Added after one try, before the first counted run

One chain on seed 2, not counted: the door opened, then the rack pull ended with an error, with the arm pressed against the oven's front. The rack pull *alone* on seed 2 works, and so it does on seeds 70 and 72, as on the earlier machine. So the setup is right, and the pull seems to fail because of what comes before it. I leave my guesses above as they are, but now fear that they are far too high.

If most chains end at the rack, the later jobs are hardly tested. So after the 15 chains I run, **on the same 15 seeds, once each**, two parts on their own:

- **Rack out alone**, from an open oven with the rack in.
- **The last four jobs**, from an open oven with the rack out.

These never count for the chain. They give the product of the single jobs on the *same* seeds, which is fairer than rates from other seeds. I expect rack out alone on 13 or 14 of 15, the last four jobs on 5 of 5 in A and 4 or 5 of 10 in B.

## Added after the 15 counted chains, before the cause test

All 15 chains ended at the rack pull. In all of them the door job left the robot standing 0.9 to 1.0 m to the left of where a run starts, beside the open door. The pull has no stand of its own: it begins from where the robot happens to stand.

**Cause test, never counted for the chain:** the same chains on the same 15 seeds, but before the pull the base is set back *by hand* to where it stood at the start of the run. This is no repair, a real robot cannot do it. It shows whether the place alone is the cause, and lets the later jobs be seen in a chain. The place is the cause if the rack comes out on at least 12 of 15. I expect 13 of 15 racks, and the whole on 4 of 5 in A and 4 of 10 in B.
