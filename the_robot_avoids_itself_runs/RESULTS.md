# The robot avoids itself: results of part (a)

**Later: the wider tests found one step that failed (`WIDER_TESTS.md`). Its cause is found and repaired, and kitchen G turned out to fail often with and without the rule: see `BACK_OFF_RESULTS.md`.**

2 January 2027. One run each unless said. The forecasts are in `PLAN.md`, pushed before the runs. How the first form of the rule stopped every task is in `FIRST_STOP.md`.

**Short answer.** Nothing that worked before broke. In physics the arm now keeps about 2 to 3 cm from its own base, where the old code runs into it. But no more doors open: in H, I and E the arm still stops short of the door's end, now because of the rule and not because of a crash. The fixed place to stand is the limit there.

## 1. Not worse

| Job | Old | New | Forecast |
| --- | --- | --- | --- |
| Nine RoboCasa tasks, seed 0 | 9 of 9 | 9 of 9 | none fails twice, 70 %: right |
| Old kitchen, whole oven job, 300, 302, 303 | 3 of 3 | 3 of 3 | 75 %: right |
| G, 406, whole oven job | all six jobs | all six jobs | 75 %: right |

The nine: CloseOven, NavigateKitchen, OpenDrawer, OpenOven, PreheatOven, SlideOvenRack, TurnOnSinkFaucet, TurnOnStove, TurnSinkSpout.

## 2. Better

The repository's fixed way. Door angle at the stop, of the full angle, and the smallest distance between arm and own base.

| Kitchen | Old | New | Forecast: door fully open |
| --- | --- | --- | --- |
| H | 0.987 of 1.05 rad, touches | 0.984 rad, 29 mm | 30 %: no |
| I | 0.984 of 1.05 rad | 0.985 rad, 29 mm | 30 %: no |
| E | 0.978 of 1.15 rad, twice, touches | 0.985 rad, twice, 22 mm | 10 %: no |
| B | 0.435 of 1.15 rad | 0.435 rad | stops in both, 60 %: right |

**A correction on E.** I said that in E the hand slips at 0.22 rad. That was a run with an earlier state of the code. With #779, #781 and #783 the old code gets to 0.978 rad twice, without the slip and without this change. What stops E now is the own body, not the grip. B still stops early; why is not looked at here.

## 3. The trial in the model again

Same ways, same order, same limits (2700 s of tries, or 8 found), door fully open.

| Kitchen | Before: tried, found | Now: tried, found | Forecast: at least one |
| --- | --- | --- | --- |
| H | 196, 8 | 830, none | 45 %: no |
| I | 438, 8 | 450, 7 | 60 %: yes |
| C | 593, none | 663, none | 15 %: no |
| F | 511, none | 806, none | 10 %: no |

- The eight ways that H had all went through the own body. Now two of them fail on the own body and six because the arm, pushed away from its body, comes 5 to 17 mm into the oven.
- I: two of the seven are old ones that always kept clear (162 mm). The other five now go round the own body by 29 to 31 mm.
- All seven of I have the torso at its lowest, and six have joint 2 at its limit, now written down for found ways too.
- H, F and C: the machine ran out of memory once and the trials stalled. H and F went on where they had stopped, until 2700 s of tries were used. C and I were cut off late, after more tries than before.

**Physics.** Forecast for both: below. Neither opened the door.

| Way in I | Room to the own body | What happened | Forecast: opens |
| --- | --- | --- | --- |
| 166 | 162 mm, the most | the hand presses on the oven with 484 N at the handle and never gets there, as before | 15 % |
| 308 | 31 mm, the most of the other five | the same, up to 1488 N | 50 %: wrong |

All seven ways of I use the same hold, and in the model all seven have the hand about 7 mm inside the oven while it takes the handle. So I expect the other five to fail there too. The model allows this hold; physics does not.

## The pair that is left out

In every run the smallest joint 6 and every press between link 5 and link 7 were recorded at each physics step.

- No press in any of the 20 physics runs with the new code.
- Joint 6 was below 0.7 rad only in E, down to 0.586 rad, for 5.4 s in the new code. The old code does the same (0.593 rad). Elsewhere the smallest was 0.895 rad (I), 0.899 (H), 1.01 (G), 1.06 (old kitchen), 1.055 (the nine tasks).
- So the gap that nobody watches is reached in one kitchen, without a touch so far. Forecast: joint 6 below 0.7 in any run, 25 %: it happened. A press, 5 %: none.

## Time for one control step

Median, each task twice, alone on the machine.

| Task | Before, ms | Now, ms | Longer, best of two |
| --- | --- | --- | --- |
| OpenOven | 4.6 and 4.1 | 5.3 and 5.1 | 26 % |
| CloseOven | 6.1 and 4.1 | 5.8 and 6.0 | 41 % |
| TurnOnStove | 3.6 and 3.4 | 4.2 and 5.9 | 25 % |

About 1 to 1.7 ms or 25 to 40 % longer. Forecast was 5 to 25 %: too low. The same run differs by up to 50 % between two repeats, so the number is rough.
