# The door keeps only RoboCasa's own solid shapes: plan and forecast

Written and pushed before the runs, 2 January 2027.

**Question:** does the oven door stay shut by itself once cutting its handle off gives it no new solid pieces, and does anything that worked get worse?

**Code.** *Old:* `experiment/box-handles-in-three-kitchens` (whole oven job with all repairs, #779, #781). *New:* the same, plus the one change of `robocasa-road/door-keeps-its-own-solid-shapes`. Nothing else differs.

**1. All 21 ovens, robot still, 3 s of simulation.** Old, new, and as RoboCasa has the door (handle left on). Measured: the door's angle and what the door touches. *Stays shut:* never more than 0.005 rad from where it starts.

**2. Oven033, whole job, old and new:** seeds 300, 302 and 303, the first three that were done in the count of 300 to 314.

**3. B (4:13, seed 401) and J (35:20, seed 409), once each, new code.** Nothing is repaired, whatever happens.

## Forecast

| | forecast | how sure |
| --- | --- | --- |
| 21 ovens, new | 20 stay shut; one may not, because RoboCasa's own shapes already touch a little in some | 60 % for 20 or 21 |
| 21 ovens, old | 15 stay shut | low |
| Oven033 | 3 of 3 old, 3 of 3 new | 75 % |
| B | the hand slips off the flat bar while the door opens, as in E | 45 %; else the door opens and the rack fails, 35 % |
| J | the hand still does not get round the bar, 2.1 cm of room | 50 %; else the door opens at least partly, 45 % |

Whole jobs in B and J: 0 of 2.

**Shows me wrong:** a door that stays shut as RoboCasa has it but not with the new code, or a seed of Oven033 that is done with the old code and fails at the door with the new.
