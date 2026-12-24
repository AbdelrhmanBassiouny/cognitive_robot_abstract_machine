# The check for room: result

**There is room above plain notes, but whether a better memory would fill it is open.** Two of the three requirements are met, one is
counted as not met: the model that is told the true facts is only 2.9 points above the notes, and 5 were required. After the runs a fresh judge
found that this control was *told something false* about two causes ([judge_report.md](judge_report.md)). So the missed requirement stands as it was
counted, but it proves nothing. The long run has not been started.

This check answers only how much better a memory could *act*. It says nothing about what can be checked or proven about a memory, and a small
lead over the notes does not by itself speak against the long run.

Points per 100 failures in the exam after 300, workshops 3 and 4 together, 200 failures:

| solution | points | solved | person called | in vain | broken or spilled |
|---|---|---|---|---|---|
| best possible (an estimate) | 47.4 | 103 | 73 | 21 | 3 |
| told the true facts, no memory (a control) | 34.5 | 88 | 69 | 32 | 11 |
| notes with look-ups | 31.6 | 73 | 91 | 35 | 1 |
| learned trees | 11.8 | 35 | 131 | 30 | 4 |
| no memory | -8.8 | 56 | 0 | 94 | 50 |

| question | required | found (95 percent range) | workshop 3, workshop 4 | met |
|---|---|---|---|---|
| Is there room? Best possible above notes | 10 | 15.8 (8.5 to 22.9) | 18.8, 12.8 | yes |
| Is it room for a memory? Told the facts above notes | 5 | 2.9 (-4.8 to 10.2) | 5.0, 0.8 | **no** |
| Is there anything to remember? Notes above no memory | range above 0 | 40.4 (30.5 to 50.2) | 38.5, 42.2 | yes |

## The fault in the control

The page of facts (`../long_run/prompts/last_period.md`) was written by the author and not checked against the simulated failures. Two signs in it are false:

| cause | what the page said | what is true in the last period of workshops 1 to 4 |
|---|---|---|
| slippery cup | there is no small lift | all 76 such cups have a small lift, half of them with a load of 0.4 or less, none above 1.4 |
| wobbling stand | in the small lift the opening changes far below 0 and the load is near 0 | in all 34 cases the opening changed by less than 1.5 downwards; half have a load of 3 or more |

Both signs fit the period *before*, failures 100 to 199: there slippery cups have no small lift, and most wobbling ones that have one lose the cup in it. The page
kept them although the last period differs. (The judge's 40 slippery cups are those of workshops 3 and 4.)

So the model took slippery cups for wobbling ones: it carried 9 of the 22 cups that were only slippery slowly, broke 4 of them and solved none. Only the control
got this page; the other four solutions are not touched.

*Estimated afterwards, not run:* with the right decision for these 22 cups and all other decisions as they were, the control would be 5.5 points
above the notes (-1.8 to 12.5) instead of 2.9, just over the 5 required. The answer to the second question hangs on this one false sentence. To answer it,
the page has to be corrected and checked by a program, and the control run again.

The page stays in the repository as it was sent, because it belongs to the saved runs.

## How to read it

- **The author had seen a pilot that pointed to yes** for all three questions, before writing the plan. The second answer came out differently.
- **Two workshops say nothing about others.** The ranges redraw the failures only.
- **None of the leads near its limit is certain.** The range of the second lead reaches from -4.8 to 10.2, and that of the first begins at 8.5, below the 10 required.
- **What the look-ups changed cannot be told apart from the workshop.** In the pilot (workshop 1, no look-ups) the notes had 25.0
  points and were 11.0 below the model that is told the facts and 20.0 below the best possible. Here they have 31.6, and are 2.9 and 15.8 below. That
  would fit look-ups that help, but no workshop was run both ways. The notes looked something up 83 times in 120 blocks, of 720 times allowed.
- **The best possible is an estimate, and no memory gets what it gets:** the true facts and the results of *all* plans on about 1600 other failures,
  also from workshops 1 and 2. It hardly rises with more material (46.1, 46.4 and 47.9 points from a quarter, a half and three quarters of it).

## Where the notes lose, looked at afterwards

Not planned beforehand, so only a hint. 13.0 of the 15.8 points come from 26 failures in which the notes call a person although a plan solves it.
The notes break almost nothing (1 of 200, the model that is told the facts 11), and they pay for that caution. Summed over all failures the
largest losses are where a stool stands in the way of a drawer *and* something else is wrong too (8.5 of 31.5 points), then failures with an overfull cup (8.0), and a wobbling
stand (6.0). A stool alone is always solved. With overfull cups knowing the facts makes up almost the whole difference.

The exams after 10 to 200 have only 50 failures; the notes fall there from about 55 to 39 points when the workshop has changed once. In the exams after
100 and 200 the solutions were told the failure numbers 100 and 200, which already belong to the next period, though the failures come from
the period before. That may bend this curve; the exam after 300 is not touched by it.

So a solution can beat the notes here in two ways: by choosing better from the measurements, which rules and programs may do since they decide
without the model, or by daring more where it has evidence. Both are guesses.

## Files

`plan.yaml` was checked by somebody else and pushed before the first counted run, and was not changed. `runs/` has one folder per run with every
decision and its reason, the notes after each block, every prompt and answer, what the robot measured, and the positions of all
joints five times a second. All solutions with a language model use the same mid-size model at medium effort; its name is left out here on purpose. `python count.py` prints `results.json`. The ten runs cost 44 dollars at list prices.
