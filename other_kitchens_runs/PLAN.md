# The whole oven job in other kitchens: what differs, and a forecast

Written and pushed before the first run, 2 January 2027. What is said here about kitchens comes from building them and measuring, and from asking each job for its plan. Nothing was moved, no physics.

## The question

12 of 15 whole jobs, but all in one kitchen with one oven. Where does the chain break elsewhere, and of what kind are the causes?

## Which kitchens there are

- RoboCasa has 60 layouts. It allows its oven tasks in **15**: 2, 4, 7, 9, 12, 15, 17, 18, 29, 31, 34, 35, 37, 39, 42.
- The style chooses the oven. The 60 styles use **21 different ovens**. Each has a door, a rack and a temperature knob.
- That gives 900 kitchens. I measured 119 of them, every layout and every oven at least once. For 7 more, RoboCasa found no place for its things within 45 s.

**In what they are all alike:** every door is hinged at its bottom edge and comes down. Every rack slides straight out. The racks resist the same, and the hinges too, but for Oven031 (five times the damping).

**In what they differ:**

| | the kitchen of all runs so far | the others |
| --- | --- | --- |
| Height of the handle | 1.07 m | high: 1.01 to 1.29 m (layouts 2, 4, 7, 9). Low: 0.80 to 0.90 m (the other eleven) |
| Height of the rack | 0.80 m | 0.54 to 1.12 m |
| Door, hinge to top | 0.50 m | 0.37 to 0.56 m |
| Weight of the door | 6.6 kg | 3.5 to 32 kg (Oven051 32, Oven052 24, Oven038 15) |
| Width of the door | 0.75 m | 0.59 to 0.75 m |
| Free floor before the oven | over 4 m | 1.2 to 1.6 m in 7 layouts (4, 7, 15, 18, 31, 35, 42), mostly an island |
| Free floor to the robot's left | 1.85 m | 0.40 m in 15, 18, 39; 0.75 m in 12 |
| Free floor to its right | over 4 m | 0.40 m in 34 |
| Counter with the food | 0.6 m to the right of the oven, same wall | other side (34, 42), 1.4 to 1.7 m away (15, 18, 29), another wall (9, 12), the island behind the robot (31) |
| Knob | above the door, to the left | above the door, left or right; on Oven050 below the door |
| Rack levels | one | one on 8 ovens, two on 13 |

**Really different ovens, as the robot's code sees them.** The code finds the handle only if RoboCasa models it as a cylinder. It finds the rack's front bar as the box that reaches furthest out.

| | handle is a cylinder | handle is made of boxes |
| --- | --- | --- |
| rack has a front bar of its own | **Oven033** (style 1, the one of all runs so far) | 034, 047 |
| rack is one thin plate; the "bar" is the whole plate, its middle 15 to 25 cm behind the front edge | 038, 052 | 031, 037, 039, 041, 042, 043, 044, 045, 046, 050, 051, 053 |
| the "bar" is a short end piece or a side rail | none | 032, 036, 040, 054 |

So by reading alone: **18 of the 21 ovens have no handle the robot knows of** (51 of the 60 styles), and only 1 of the 21 has both a handle and a front bar it can find. The robot does not say so; the door job ends with a programming error (`'NoneType' object has no attribute 'root'`).

(The rack was looked at on one level of each oven.)

## The runs

The unchanged code of `experiment/whole-oven-with-all-repairs` (83386d8a3a), the same six jobs and settings. The kitchen is set from outside. Nothing by hand, no number tuned, nothing repaired. 10 kitchens, seeds 400 to 419, one run each, three at a time, no films. In this order, first 400 to 409, then the second seed of each:

| | layout, style | oven | what differs | seeds |
| --- | --- | --- | --- | --- |
| A | 7, 1 | 033 | 10 cm higher, island 1.25 m in front | 400, 410 |
| B | 4, 13 | 051 | box handle, island 1.46 m in front | 401, 411 |
| C | 42, 54 | 052 | low, plate rack, island 1.2 m in front, food on the other side | 402, 412 |
| D | 12, 1 | 033 | 17 cm lower, 0.75 m free on the left, food on another wall | 403, 413 |
| E | 31, 10 | 043 | box handle, low, food on the island behind | 404, 414 |
| F | 34, 24 | 038 | low, short door, plate rack, wall at 0.40 m on the right, food on the other side | 405, 415 |
| G | 9, 1 | 033 | 10 cm higher, food 2.5 m away on another wall | 406, 416 |
| H | 29, 1 | 033 | 20 cm lower, open floor, food 1.4 m away | 407, 417 |
| I | 15, 1 | 033 | 20 cm lower, wall at 0.40 m on the left, 1.4 m in front, food 1.7 m away | 408, 418 |
| J | 35, 20 | 050 | box handle, narrow door, knob below the door | 409, 419 |

**This choice is not a fair sample.** Five of the ten have the one oven the code can handle, one in 21 would be fair. Otherwise nearly all runs would end at the same missing handle and say nothing about the rest. For RoboCasa as a whole, the count of ovens above is the honest number, not the share of these 20 runs.

- **Done** is as before: RoboCasa's check and no error. Whole: all six at their turn, and the last four still hold at the end.
- **Time limit** 90 minutes of computing. Only a run the machine stops for lack of memory is repeated, and named.
- **Stop:** if none of the first 6 runs gets past the door, I stop and report.
- **Films:** two kitchens, run once more after the count.
- Two same runs can end differently. A kitchen that works once of two is called that, no more.

## Forecast

| | where I expect the break | why |
| --- | --- | --- |
| B, E, J | door, at once, 6 of 6 | no handle known |
| C, F | door opens in 2 of 4; rack never comes out, 0 of 4 | the hand goes for the middle of the plate, inside the oven |
| A, G | door opens in 4 of 4, rack out in 3 of 4; food done in 2 | close in height to the known kitchen; the island and the far counter are new |
| D, H, I | door opens in 4 of 6, rack out in 2 of 6, food in 1 | the torso height for the rack is a fixed number (2 cm), the hand comes down onto the bar at a fixed slant, and the door's stand is on the left, where I has a wall |

| of 20 runs | reached | done |
| --- | --- | --- |
| door open | 20 | 10 |
| rack out | 10 | 5 |
| food onto the tray | 5 | 3 |
| rack in | 3 | 3 |
| door shut | 3 | 2 |
| oven on | 2 | 2 |
| **whole job** | | **2** |

0 to 5 whole jobs would not surprise me.

## How the causes are sorted

Each failed run gets one cause, for the first thing that went wrong:

1. **A number that fits only the old kitchen:** a fixed height, distance or angle, and another value would have done.
2. **Assumed and not checked:** it could be seen from the model before moving, and the code did not look.
3. **Could not be known before trying:** friction, weight, a part that sticks. Only if nothing in the robot's model shows it. If a plan made from the model would have shown it, it goes to 1 or 2.
4. **No way with this robot:** no stand or reach exists. Only if shown, not when one try failed.

If I cannot tell from the records, I say "not clear" and do not put it into 3.

My forecast for the sorting of about 18 failures: 2 is the largest (about 11), then 1 (about 5), 3 at most 1, 4 at most 1.

## What would show me wrong

- A box handle gets past the door, or a plate rack comes out.
- All low kitchens work: then height does not matter as I think.
- Two or more failures of kind 3: then there is a real case for learning from experience here.

## Correction while the runs were going

After run 401 had ended, before I looked at any other, I corrected numbers in the first section (how many kitchens were measured, the greatest heights, which layouts have little floor, ovens with two racks) and added the weight of the doors, which I had overlooked. Forecast, kitchens, rules and seeds are unchanged.
