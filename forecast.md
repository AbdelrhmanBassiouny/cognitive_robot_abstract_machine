# Three repairs of the food job: measure and forecast, written before any run with them

Code without the repairs: `ff90c9593`. With them: `d689c83db`. The repairs: the side is chosen before the hand moves
(a), the fingers close until both press on the food and the hold is checked before and after the lift (b), and the
touch that ended the lowering counts (c). The set point of the fingers that runs away (cause 1 of the earlier page) is
not repaired here; another session does that.

## What is run

- Check: seeds 200 to 212 with the repairs, once each. The runs without them exist already.
- Count: seeds 213 to 222, which nobody has looked at, with and without the repairs, once each.

Every run does the door and the rack first, with the base set back by hand before the rack. Seed 201 always stops at
the rack, so it is not run.

## Measure

1. Runs done, as RoboCasa judges it, out of the seeds that reach the food.
2. For each run not done, the first step that went wrong, and whether the error is raised there.
3. Failures that come from cause 1. Rule: an empty hand or a hand that should close keeps a finger standing still while
   its set point is more than 5 mm away from it, and the step ends or gives up before that finger has moved.

## Forecast

- Check seeds: 202, 203, 204, 206, 210 and 211 done. 200, 205 and 208 still fail at the opening (cause 1). 209 is
  refused before the hand moves, 88 mm against 79 mm. 207 gets past the choice of the side and the touch, and slips out
  of the fingers, which the check now says. 212 still holds its food and cannot carry it. That is 6 of 12, against 3 of
  12 without the repairs.
- Unseen seeds: 2 to 4 of 10 done without the repairs and 4 to 6 with them. Two to four of the failures without the
  repairs are cause 1.

## I am wrong if

- a seed that was done without the repairs is not done with them and cause 1 is not the reason;
- a hand without food rises, or "nothing touched" is raised after a touch ended the lowering;
- food that is too wide on every side is reached for;
- on the unseen seeds the repairs win no seed, or win no more than they lose.

One run per seed cannot tell one or two seeds of difference from chance in general. But both runs of a seed start from
the same moment, so a changed result can be followed to the step where the two part.
