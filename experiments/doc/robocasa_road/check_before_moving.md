# Check the whole movement before starting: design, nothing built

**In short.** Before it moves, the robot tries the whole movement in its own model, and only starts if all of it works with room to
spare. **For places, distances and reach this is a solved problem, with no research question in it.** Our code base already holds
most of it, and the oven jobs do not use it. What stays open is small: slipping, and a model that is wrong.

## What must be checked

1. **The stand:** free, and the robot can drive there. It keeps 5 cm while driving, so 3.6 cm is too close.
2. **The hold:** the hand reaches the handle there without touching anything else.
3. **Every point of the path:** reach, joint limits and distance, with the door and the rack moving too, and the arm able to go from
   each point to the next.
4. **The way out:** letting go and backing off, at the end of the path.
5. **The goal the job really needs,** worked out from the next step (below).
6. **Room to spare:** the smallest distance and the nearest joint limit over the whole path, as numbers, not only yes or no.

## How far must the door be open? As far as the next steps need

Plan backwards. Take the space that the next steps sweep: the rack coming out, the hand and arm moving it, the food going on. The door
must be out of that space. The smallest such opening, plus room, is the goal. RoboCasa's 90 % is not part of it.

I worked this out for the rack alone, from the model, without physics (branch `experiment/how-far-the-door-must-open`):

| | the rack misses the door from | our door stopped at | room for the rack there |
| --- | --- | --- | --- |
| F | 94 % open | 97 % | 1 cm |
| H, I | 84 % open (80 % still touches) | 94 % | 3 cm |

- **RoboCasa's 90 % is wrong both ways:** too little for F, where the rack would hit the door, and more than the rack needs in H and I.
- **The arm needs more than the rack.** If the robot moves as it did in G's good run, it touches the door when that is 98 % open, and at
  100 % it has 2.6 mm left. So at 94 % the rack would pass but that way of moving the arm would not. Another stand or hold may.
- So stand, hold and opening must be chosen **together over two jobs**. Today each job is a plan of its own.
- Not known: whether the door stays at 94 % or falls open when the hand lets go.

## What our code base already has

| For | There is | Missing |
| --- | --- | --- |
| trying first | **`ActionTrial`** in coraplex: runs a choice, *and the rest of its plan*, in a copy of the world without physics, and throws it away if it fails | only used for choices left open. The oven jobs fix stand and hold, so nothing is tried. Yes or no, no room to spare. It puts the base in place without driving |
| the stand | `StandFinder`, `RobotClearance` (rack jobs); `ReachabilityLocation`, maps of free floor (coraplex) | reach is judged by arm length only; the door job uses a fixed stand |
| the path | giskard moves along the door's arc and keeps the distances | looks only a moment ahead, so it finds a dead end by being in it |
| questions to the world | `is_pose_free_for_robot`, `InsideOf` and others for EQL | none for "can be reached" or "is in the way of this movement" |

I read this code; I did not run `ActionTrial` on the ovens.

## What others do

| Work | What it gives us | I read |
| --- | --- | --- |
| [Vahrenkamp and others 2013](https://h2t.iar.kit.edu/pdf/Vahrenkamp2013.pdf) | Stands from which *every* point of a door's path is reached without collision, each stand judged by its worst point. Shown for a dishwasher, a drawer and a fridge, in simulation | the parts on paths |
| [Gupta and others 2023](https://arxiv.org/abs/2303.01484) | Whole arm path for doors and drawers, checked against the kitchen *and the moving door*, and between the points | parts |
| [Gupta and others 2024](https://arxiv.org/abs/2402.17767) | The same on a real robot, unseen kitchens: 19 of 31. Their failures: mostly seeing (59 %), then the handle slipping out (25 %); none by planning | most |
| [Jiao and others 2021](https://arxiv.org/abs/2108.01264) | Base, arm and door planned as one chain. Planning base and arm apart: 48 % on the door. Simulation | parts |
| [Kaelbling and Lozano-Pérez 2011](https://people.csail.mit.edu/lpk/papers/hpnICRA11Final.pdf) | **Plans backwards: the space a later movement sweeps must be cleared by an earlier step.** This is our question about the door | parts |
| [Toussaint 2015](https://www.ijcai.org/Proceedings/15/Papers/274.pdf), [survey 2020](https://arxiv.org/abs/2010.01083) | All numbers of all steps chosen together, so that later steps shape earlier ones | parts |
| [Integration of robot and scene 2025](https://arxiv.org/abs/2508.18627) | Plans through several steps, but how far the door opens is given by hand | most |
| [Wu and others 2026](https://arxiv.org/abs/2604.05430) | Room to spare: the base may only stand where the places *around* the goal are reached too | parts |

## How it would have judged our failures

"Found" means another posture was found in the model. None was carried out.

| | It would have said | Instead | How sure |
| --- | --- | --- | --- |
| A | No: at the end of the pull the arm is 8 mm and the hand 6 mm from the door | found: 24 free postures with the rack fully out | medium |
| C | No: the way out is missing, the hand cannot back off even 3 cm | found: hand turned by 90 degrees, 15 free postures | high |
| D | No: the stand is 3.6 cm from a cabinet. `ActionTrial` alone could miss this, as it does not drive | found: 31 free postures | high |
| F, H, I | No to "fully open": not reached from any of 90 stands. Yes to what the rack needs | opening found; the arm's way for the rack not looked for | high for the no, low for the rest |
| G, repeat | Yes, **with almost no room**: 2.6 mm. The good run and the failed one are 1 mm to 1 cm apart. It should look for a better way, or say "risky" | not looked for | medium |

Since then B, E and J: **it would have been wrong on B**, where our own model jams the door. On E it would say yes, and the hand slipped.

## What is left open

- **Is any of it research? Not the check itself.** Each part is known, and at most the combination with EQL is ours. I would not sell it as new.
- **How much room is enough** may be learned from the robot's own drift, instead of a number set by hand. Small, and close to Wu and others.
- **What the check cannot see:** a hand that slips (E), a thing that sticks, a wrong model (B). If the robot knows what *should* happen, every
  difference is a sign: "the model said yes, the door did not move". **This is where learning from tries would belong**, once the check has
  taken away the failures that need no learning. So far that is one run, E.

## Before keeping a lesson: could the model be wrong?

In B the robot would have learned "this door is stuck", and that lesson would be our own mistake. Cheap questions come first:

- **Is the model at peace with itself?** Let it run with the robot still. A door that moves by itself, or sits 2 cm inside the oven, is a
  wrong model. This alone would have found B and J, before any touch.
- **Did the surprise start before the robot touched it?** B's door stood ajar before the touch, so the robot did not cause it.
- **Where does the surprise follow?** If it comes back with other doors of the same model but not with another way of modelling
  this door, blame the model, not the door.

Until these are answered, keep what was *seen* ("pulled with 70 N, did not move, model in doubt"), not what it *means*. On a real robot the
simulation is not the thing itself: there only the last two questions help, and the second needs a look at the door before the touch.

## What would show the idea wrong

First replay, no new runs: the check on the 20 old runs, told nothing about how they ended.

- **Wrong if** it says yes to any of the 12 runs of A, C, D, F, H and I, or no to G.
- **Too weak if** new kitchens it says yes to still fail by touching or by not reaching, in more than 1 of 5.
- **Too strict if** it says no where the old code gets through.
- **Too slow if** it takes longer than the job itself, a few minutes.
- **Not needed if** a simpler rival does as well: the same jobs with the stand left open and `ActionTrial` as it is.

My forecast: it stops most failures by touching, and the next ones are slipping hands. **So start with the rival**, since it exists: leave
stand and hold open, put "door open" and "rack out" into one plan, and measure the room. Only add what it then lacks.

## Questions for you

1. Shall I try the rival on A, C, D, F, H, I and G, in the model only?
2. If no way has enough room, should the robot refuse, or go on and say "risky"?
