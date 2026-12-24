# The check for room: result

**Two of the three requirements are met, one is not.** Plain notes stay well below the best possible after 300 failures. But the same
model does hardly better when it is told all the true facts. So most of the room is not one of *remembering facts*, and by our own plan the
workshop would have to be made harder before the long run. The long run has not been started.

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

## How to read it

- **The author had seen a pilot that pointed to yes** for all three questions, before writing the plan. The second answer came out differently.
- **Two workshops say nothing about others.** The ranges redraw the failures only.
- **The missed requirement is not proven wrong either.** The range reaches from -4.8 to 10.2, so the true lead in these two workshops could be 5 or more.
- **What the look-ups changed cannot be told apart from the workshop.** In the pilot (workshop 1, no look-ups) the notes had 25.0
  points and were 11.0 below the model that is told the facts and 20.0 below the best possible. Here they have 31.6, and are 2.9 and 15.8 below. That
  would fit look-ups that help, but no workshop was run both ways. The notes looked something up 83 times in 120 blocks, of 720 times allowed.
- **The best possible is an estimate.** It hardly rises with more material (46.1, 46.4 and 47.9 points from a quarter, a half and three quarters of it).

## Where the notes lose, looked at afterwards

Not planned beforehand, so only a hint. 13.0 of the 15.8 points come from 26 failures in which the notes call a person although a plan solves it.
The notes break almost nothing (1 of 200, the model that is told the facts 11), and they pay for that caution. Most of the loss is with
slippery, overfull and wobbling cups. The control loses there as well, except with overfull cups, where knowing the facts makes up the
whole difference. The exams after 10 to 200 have only 50 failures; the notes fall there from about 55 to 39 points when the workshop has changed twice.

So a solution can beat the notes here in two ways: by choosing better from the measurements, which rules and programs may do since they decide
without the model, or by daring more where it has evidence. Both are guesses.

## Files

`plan.yaml` was checked by somebody else and pushed before the first counted run, and was not changed. `runs/` has one folder per run with every
decision and its reason, the notes after each block, every prompt and answer, what the robot measured, and the positions of all
joints five times a second. `python count.py` prints `results.json`. The ten runs cost 44 dollars at list prices.
