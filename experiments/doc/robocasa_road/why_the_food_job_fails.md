# Why the food job fails

The robot takes food from a plate on the counter and puts it on the oven tray. In 40 recorded runs (seeds 200 to 209)
it managed 2. Seven stopped at the rack, 31 after it. This page explains the 31. Nothing is repaired here.

**Four causes, and they stack: removing one often only shows the next.**

| Cause | Runs of 31 | Seeds | Checked by changing it |
|---|---|---|---|
| **1. The fingers' command runs away.** The simulation adapter adds every commanded movement to a finger's set point and never bounds the sum. A finger held back by its end stop stores up command, and stands still until that is counted back. One finger with 40 mm of travel was sent to 1698 mm. | 10 | 200, 205, 208, 209 | Bounding it finishes 200 and 208. 205 and 209 then meet cause 4. |
| **2. The fingers stop at the wrong width.** They close to the widest extent of the whole food. Where they stand, a drumstick or a fish is thinner (41 mm instead of 78), so they never touch it, and the hand rises empty. | 7 | 202, 206 | Closing to the width between the fingers finishes 202. 206 then meets cause 3. |
| **3. A touch is seen and then forgotten.** Lowering stops at the first touch. A second check asks a moment later whether it *still* touches. The food has bounced off by then. | 6 | 204, 207 | Accepting the touch already seen finishes 204, and 206 together with cause 2. 207 then meets cause 4. |
| **4. The food is too wide for the hand** on the side it chose (81, 85 and 97 mm; the hand opens 79). | 3, and behind 1 and 3 in others | 205, 207, 209 | Turning the hand to the narrowest side finishes 205 together with the other three changes. |
| Not explained | 5 | 203 (4), 200 (1) | 203 lost its grip in all 4 recorded runs, but worked unchanged here. |

With changes, 200, 202, 204, 205, 206 and 208 were done at least once. **209** is 88 mm wide even at its narrowest.
**207** (broccoli) slips out of the hand although it fits. Both need another way of holding.

## On seeds not used before

Unchanged, the job worked on 210 and 211 and failed on 212. Cause 1 bounded, 210 and 211 still worked. On 212 the food
was held firmly, but the arm could not reach the tray with the lift at its lowest: a fifth cause, not tested. A second
start of 212 ended at the oven door before the food job.

## What I had wrong

- My first forecast for cause 1 was "the hand opens 1 mm short". Changing that did not help.
- Then I gave each finger its own goal. The hand opened, but then did not close, even on 210 and 211, where the
  unchanged job works. I blamed dry friction. The recorded set points showed the real cause.
- The errors name the wrong place. "Pose not reached" on 202 and 206 was an empty hand, several steps earlier.

## Does the robot know beforehand?

Yes, it could. It knows the food's width and how far its hand opens before it moves. The food job compares them only
after the hand has gone down. `KitchenGrasps.keep_the_grasps_that_fit` already leaves out grasps that are too wide, for
handles, knobs and other objects; the food job does not use it. The learned grasp choice in `grasp_learning` rates how
likely a lift is; the food job does not use that either. Nothing tries another side, the plate, or a push.

## What a general repair would be

1. Bound the set point of every position servo near the measured position, in the simulation adapter. The arm's
   servos run through the same code.
2. Offer several grasps, leave out those that do not fit, and take the first that does, before the hand moves. If none
   fits, say so at the start.
3. Close until both fingers press on the food, not to a width worked out beforehand, and check before lifting on.
4. Let a touch that ended the lowering count as the touch.
5. Check that the tray can be reached with that grasp before taking the food (212).

## What others do

- [Liu and others, 2025](https://arxiv.org/html/2512.18922v1): drop grasps wider than the gripper first, then rank
  the rest by whether the *placing* will work too. Read: about two thirds, the rest as a summary.
- [Pick2Place, 2023](https://arxiv.org/abs/2304.04100): choose the grasp together with the place. Read: abstract only.
- A command that grows while the motor cannot follow is known in control as
  [windup](https://en.wikipedia.org/wiki/Integral_windup); the usual answer is to bound it. Read: search summary only.

## Limits

- 52 runs, not the planned 40: wrong explanations of cause 1 cost 19. One run per change and seed; 204 unchanged was run twice.
- The 1698 mm was recorded on 205 with the dry friction of the fingers switched off. With friction on, the same
  growth was recorded on 204 (302 mm the wrong way).
- All changes were made in memory. In every run the base was set back by hand before the rack pull.
- Bounding was tested for the fingers only. Seed 201 never gets past the rack and is not covered.

[Forecasts, analysis, records and scripts](https://github.com/AbdelrhmanBassiouny/cognitive_robot_abstract_machine/tree/experiment/why-the-food-job-fails-runs)
