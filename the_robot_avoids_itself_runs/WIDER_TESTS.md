# The wider tests: one job that worked now fails

**With the new rule the robot no longer leaves the sink after turning the water hot: 0 of 12 tests pass, before 7 of 12. This meets the stop rule (a job that was done and now fails twice). Nothing was tuned and no pull request was opened.**

**Later: the cause is found and repaired, see `BACK_OFF_RESULTS.md`.**

Tests of `robocasa_atomic_tasks_test` without the stored runs, once each: 165 passed and 16 failed before, 166 passed and 17 failed with the change (one error in both, a robot of another package). The tests that differed were repeated. The first round is left out below, because it chose them.

| Test | Before | With the change |
| --- | --- | --- |
| turning the water hot, lever reaches its hot end | 4 of 6 | **0 of 6** |
| turning the water hot, hand ends outside the basin | 3 of 6 | **0 of 6** |
| turning the faucet off once the hand is out | 1 of 2 | 0 of 2 |
| turning the faucet off, hand ends outside the basin | 0 of 2 | 1 of 2 |
| turning the faucet off is refused once the water stopped | 1 of 2 | 1 of 2 |
| whole task TurnOffSinkFaucet | 1 of 2 | 1 of 2 |
| whole task TurnSinkSpout | 2 of 2 | 2 of 2 |

The last five show no difference that two repeats could prove.

## What happens

`helpers/hot_water.py` runs the same step outside the tests: 4 of 4 before, 0 of 5 with the change.

- The lever does reach hot (0.785 of 0.775 rad asked), also with the change.
- The hand is led out of the sink, also with the change.
- Then the base should back off 30 cm. With the change this is ended before it is done, and the whole job counts as failed.
- The arm stands a little differently there, up to 0.03 rad per joint. Of the pairs the rule checks, the nearest are forearm and hand, 34 mm apart; the rule starts to act at 30 mm.

**Not known:** what ends the back-off, and so whether the rule is right to refuse. No contact of the robot with itself was seen with the old code at the end of this step.

The whole task AdjustWaterTemperature was not among the nine: it already failed before, so the nine runs could not show this.

My earlier sentence "every job that worked before still works" is wrong for this step. It holds for the nine tasks and the oven jobs that were run.
