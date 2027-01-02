# Three repairs of the food job

On ten new seeds (223 to 232) the robot put the food on the oven tray in 6 runs with the three repairs and in 4 without
them. Of the 8 seeds where both got as far as the food, it went from 3 to 6. This is one run per seed, so part of it is
chance. What is left is mostly food that slips out of the hand while the arm turns or carries it.

## What changed

- **Side chosen first.** The robot measures the food across each of its sides, leaves out those that do not fit
  between the fingers, and takes the first that does before the hand moves. If none fits it says so at the start, with
  both widths.
- **Close until both fingers touch.** The fingers close until both press on the food, not to a width worked out
  beforehand. The hold is checked before the hand rises and once after. An empty hand is reported there.
- **The touch that ended the lowering counts.** Food that touched the tray and bounced free is no longer
  "nothing touched". It still fails when nothing was ever touched.

## The counts

Each run opens the door, pulls the rack and then does the food job. "Stopped earlier" means the run ended at the door or
rack, before the food job.

| new seeds | without the repairs | with them |
| --- | --- | --- |
| 213 to 222, first version | 1 done | 1 done |
| 223 to 232, final version | 4 done | 6 done |

On 213 to 222 the repairs won nothing. One of those runs (215) showed a mistake in the first repair: it took a side with
the hand half a turn round, which the wrist cannot do. It now takes each side the way round that turns the hand less.
After that change 213 to 222 were no longer new, so 223 to 232 were run.

| seed | without | with |
| --- | --- | --- |
| 223 | lost the food while lifting | lost it while carrying; it lay half beside the tray |
| 224 | touch on the tray forgotten | done |
| 225 | done | done |
| 226 | done | stopped earlier: arm too close to the oven door |
| 227 | stopped earlier | stopped earlier |
| 228 | done | done |
| 229 | dropped the food while carrying | done |
| 230 | touch on the tray forgotten | done |
| 231 | done | done |
| 232 | lost the food while turning | lost it just after the lift |

On the seeds used to find the causes (200 to 212, without 201) it was 9 of 12 instead of 3, with the first version.
Those seeds were used to build the repairs, so this number says little about new ones. Seed 207 was repeated with the
final version: the food was held, but did not reach the tray.

The finger command that runs away was not repaired in any of these runs. By the rule written before the
runs it is the direct reason for none of the old failures on 213 to 232; I had expected one or two in ten. It still made the opening slow, up to 8 s, and it still stops seed 208.

## Limits

- Two runs of one seed do not start alike. The food is the same, but after the rack pull the hand is up to 2 cm
  off. 226 shows it: it was lost before any repaired code ran.
- One kitchen, one run per seed, and a third of the runs never reach the food.

## Open problems

1. **Food slips while the arm turns or carries it** (213, 215, 216, 223, 232). Nothing checks the hold on the way, so
   the robot goes on with an empty hand. The check after the lift also takes a single moment of touch as held, which
   let 232 pass while the food was falling.
2. **The held food cannot be brought to the tray** (207, 212, 215). The lift is at its lowest or 4 cm above it. Whether
   the tray can be reached should be checked before the food is taken.
3. **Food too wide for the hand** (207, 209, 220, 221) needs another way of holding. For 221 the whole food is
   82 mm wide but only about 40 mm where the fingers go, so the robot may refuse food it could hold.
4. **The hand cannot get above the food** (217).
5. **The hand does not open** (208). The limit on the finger command in #776 is meant for this; it was not in these runs.
6. **The run stops at the door or rack** before the food job (207, 213, 218, 219, 220, 226, 227).

Forecasts, every run and the steps of the analysis are on the branch `experiment/food-job-repairs-runs`.
