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

# After the first runs, written before the second ones

Result of the first runs: check seeds 200, 202, 203, 204, 205, 206, 210, 211 and 212 done, 208 cause 1, 209 refused, 207
stopped at the oven door and was done when repeated. On 213 to 222, one was done without the repairs (214) and the same
one with them. So on the count that was announced, **the repairs did not win a seed**, and by the rule above I was wrong.

Three things I had not foreseen:

- **The hand can be turned half a turn too far.** On 215 the repaired code took the same side as the old code but with
  the hand the other way round (6 degrees instead of -173), and the wrist met its limit. The old code pointed the right
  way by luck. Repaired now: of the two ways round, take the one that turns the hand less.
- **The runs of one seed do not start from the same moment.** The food does, but the hand is up to 2 cm off after the
  rack pull. So old against new on one seed is partly chance.
- **The door or the rack stops about a third of the runs before the food job**, with and without the repairs, when the
  hand comes too close to the door.

Because seed 215 led to the repair of the turn, 213 to 222 no longer count as unseen for the code as it is now.

## What is run now

With the turn repaired (`with2`): 207, 215, 216 and 222 as a check. Then the count on ten new seeds, 223 to 232, with
all repairs and without any, once each.

## Forecast

- 215 gets past the reach. 222 takes the food the other way round than before and is done. 216 still cannot be carried.
- On 223 to 232 six or seven seeds reach the food job. Of those, one or two are done without the repairs and three or
  four with them. One or two fail from cause 1, in either column.

I am wrong if 215 still stops at the wrist, or if the repairs win no more of the new seeds than they lose.

# Result of the second runs

| seed | without (`before`) | with all (`with2`) |
| --- | --- | --- |
| 223 | lost while lifting | lost while carrying |
| 224 | touch on the tray forgotten | done |
| 225 | done | done |
| 226 | done | stopped at the oven door, before the food job |
| 227 | stopped at the oven door | stopped at the oven door |
| 228 | done | done |
| 229 | dropped while carrying | done |
| 230 | touch on the tray forgotten | done |
| 231 | done | done |
| 232 | lost while turning | lost just after the lift |

- 4 done without, 6 with. Won 224, 229, 230; lost 226. So the repairs won more than they lost, as forecast.
- 9 without and 8 with reached the food, more than forecast. Both counts are higher than forecast too (4, not 1 or 2;
  6, not 3 or 4).
- No failure was cause 1. I had forecast one or two in either column: wrong.
- 215 got past the reach, then the held food did not reach the tray. 222 done. 216 lost while carrying. All as forecast.
- 207 held its food and could not bring it to the tray.

The limit on the finger command of pull request #776 was in none of these runs.
