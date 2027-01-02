# Forecast, written before any new run

From reading the 40 stored runs (seeds 200 to 209), their code, and the food's size in the composed kitchens. Nothing was run for it.

Of the 40 runs 2 are done, 7 stop at the rack and 31 at the food. Three of the error messages do not say what went wrong:

- "Fingers driven to their widest position" comes up while the hand still hangs above the food, empty. The food is not involved yet.
- "Nothing touched the tray within 0.160 m" comes up after the hand went down 3 to 8 cm, not 16. The lowering ends early only on a touch. So there was a touch, and it was gone when the check looked one moment later.
- Two of the ten "nothing touched" runs (seed 207) are not at the tray. There the hand comes down onto the food.

## What I think explains the 31

| | Cause | Runs | Seeds |
| --- | --- | --- | --- |
| A | The empty hand does not open to within 1 mm of its widest, and that counts as a failure | 10 | 200, 205, 208, 209 |
| B | The fingers stop at the food's overall width. Where they stand the food is thinner (a drumstick's bone, a fish), so they hold it loosely or not at all | 11 | 202, 203, 206 |
| C | A touch ends the lowering, and the check afterwards asks whether it touches *now* | 6, and maybe the 4 of seed 203 instead of B | 204, 207 |
| D | The food is wider than the hand, along the side chosen | 3 | 205, 209 |
| - | Done, but not accepted | 1 | 200 |

A and B together would be 21 of 31, with C 27.

Behind each other: D stands behind A on seeds 205 and 209, and behind C on 207. So A alone should change the error there but not make the job succeed.

## What one change each should do

- **A, accept the opening within 3 mm:** seed 200 succeeds; 205 and 209 then fail as too wide; 208 (78 mm in a hand of 79 mm) gets further and fails at the food.
- **B, close to the food's width between the fingers:** 202 and 206 hold the food. 203 holds it firmly.
- **C, remember the touch:** 204 and 207 get past the lowering. 207 then fails as too wide.
- **D, grasp across the narrowest side:** 205 (78 mm) and 207 (75 mm) fit, 209 (88 mm) does not fit any way from above.
- All four together: most seeds but 209 succeed.

**I am wrong if** a change leaves the seeds it is for failing at the same step with the same error, or if a change it is not for helps as much.

## Correction after the first runs, written before the runs it is about

Cause A was described wrongly. On seed 205 change A did not help: both runs with it stopped at the same step with the
same error as the unchanged run. The samples show why. The hand is not 1 mm short. One finger is fully open (40.0 mm)
and the other has not moved at all (0.0 mm). The opening gives only the distance between the fingertips as its goal, so
the two fingers open one after the other. Sometimes the second one starts about a second later, and sometimes never.

New change E: the opening sends each finger to its own open position. Nothing else changes.

Forecast for E: seeds 200, 205, 208 and 209 get past the opening. Then 205 and 209 stop because the food is too wide
for the hand (D stands), 208 gets to the grasp, and 200 is done. With E and D together, 205 holds its food and 209 does
not fit. I am wrong if any of the four still stops at the opening.

## Forecast for the combinations, written before they ran

All changes together (B, C, D, E): 200, 204, 205, 206, 207 and 208 are done, 209 is not (88 mm at its narrowest).
B without D could also make 205 and 209 fit, because then the width between the fingers is what is compared with the
opening. On unseen seeds 210, 211 and 212 the unchanged job fails on at least two, and all changes together are done on
at least two of those that get past the rack.

## Second correction, written before the runs with change F

The combinations with E were worse than forecast. In all of them the grip step ended after about one second with the
fingers still wide open, also where nothing was in their way (208) and where the unchanged job had closed them (210,
211). The unchanged run of 202 shows the same. In the runs that do close, the fingers also stand still for up to half a
second and more before they start. So there is one fault behind the opening and the closing: a finger at rest starts
late, sometimes later than the step is willing to wait. The finger joints have dry friction of 1 N and a stiffness of
1000 N/m, so a finger at rest does not move until its set point is 1 mm ahead of it.

Change F: the finger joints have no dry friction in the simulation. It is a test of this explanation, not a repair.

Forecast for F: 205 and 208 open both fingers without E. 205 alone then stops as too wide. With B, C and F together the
fingers close on 205 and 208. I am wrong if a finger still does not start, or if the recorded set point is already more
than 1 mm ahead while the finger stands still.

## Third correction: the friction explanation is wrong, written before the runs with change G

The recorded set points refute it in the way named above: the fingers stand still while their set points are far ahead.
On seed 205 a finger with 40 mm of travel was sent to +1698 mm, the other to -307 mm. (The stiffness is also 20000 N/m,
not 1000, so dry friction would hold a finger back by only 0.05 mm.) With F the hand of 205 opened only because the
stored command was counted back just before the 5 s limit. The simulation adapter adds every commanded movement to the
set point and never bounds the sum. A finger that is held back, by its end stop or by the other finger, stores up
command, and the next step has to count it back before the finger moves. This is the same kind of fault as the push
stored in the arm.

Change G: each finger's set point stays within 3.5 mm of where the finger is, which still gives the full 70 N.

Forecast for G: 200, 205 and 208 open within about a second. 205 alone then stops as too wide. The fingers close
where the food fits. With B, C and G together 200, 205, 208 and 212 are done, and 209 still is not. I am wrong if a
finger still stands still at the start of a step.

## Last three runs, forecast before they ran

G alone on 210 and 211, where the unchanged job works: both stay done. C, D and G on 207: the food is held and carried.

## How the forecasts came out

| Forecast | Result |
| --- | --- |
| A, opening accepted within 3 mm | Wrong. No help on 205; not run on the others after that |
| B, width between the fingers | Right on 202 (done) and 206 (held, then stopped by C). 203 worked unchanged, so nothing learned there |
| C, remember the touch | Right: 204 done, 207 got past the lowering and was then too wide |
| D, narrowest side | 205 fits and is done with B, C and G. 207 fits but slips out. 209 does not fit |
| E, a goal for each finger | Right about the opening on all four seeds, wrong about the rest: the hand did not close |
| F, no dry friction | The explanation is wrong. The opening of 205 was luck of timing |
| G, bounded set points | Right: 200 and 208 done by it alone, 205 and 209 then too wide, 210 and 211 still done. 212 not run: its second start ended at the oven door |
| C, D and G on 207 | Wrong: the broccoli still slips out at the lift |
| Unseen seeds: at least two of three fail unchanged | Wrong: one of three failed |
