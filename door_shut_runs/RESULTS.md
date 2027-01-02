# The oven door keeps only its own solid shapes: 20 of 21 doors now stay shut, before 11

Cutting the handle off used to give the oven door up to 32 solid pieces of our own. They reached into the oven and pushed the door. Without them every door behaves as RoboCasa has it, and the old kitchen still works: 3 of 3 whole jobs with the old and with the new code.

In B and J the door now moves freely, but neither run finishes. **B ends as E did: the hand slips off a flat bar. J ends as C did: the door is fully open and the hand cannot back out.**

## 1. All 21 ovens, robot still, 3 s

How far the door moved by itself, in radians; *shut* means never more than 0.005. The last column is how deep the door of the old code was inside the oven, in mm.

| oven | old | new | RoboCasa's own, handle left on | old: inside by |
| --- | --- | --- | --- | --- |
| 031 | **1.151** | shut | shut | 0.0 |
| 032 | **0.043** | shut | shut | 12.6 |
| 033 | shut | shut | shut | 0.0 |
| 034 | **0.173** | shut | shut | 7.4 |
| 036 | **1.150** | shut | shut | 7.7 |
| 037 | shut | shut | shut | 0.0 |
| 038 | **0.012** | **0.012** | **0.012** | 0.1 |
| 039 | **0.010** | shut | shut | 1.0 |
| 040 | **0.012** | shut | shut | 0.4 |
| 041 | shut | shut | shut | 0.0 |
| 042 | shut | shut | shut | 4.0 |
| 043 | shut | shut | shut | 0.0 |
| 044 | shut | shut | shut | 0.0 |
| 045 | shut | shut | shut | 0.0 |
| 046 | shut | shut | shut | 0.0 |
| 047 | **0.040** | shut | shut | 7.7 |
| 050 | **0.040** | shut | shut | 1.7 |
| 051 | **0.146** | shut | shut | 22.5 |
| 052 | shut | shut | shut | 0.0 |
| 053 | shut | shut | shut | 0.0 |
| 054 | shut | shut | shut | 0.0 |
| **stay shut** | **11** | **20** | **20** | |

- Ovens 031 and 036 fell fully open by themselves with the old code. For 031 I saw no contact; I looked only four times a second, so a short push can be missed.
- **The one left, 038 (kitchen F), is RoboCasa's own:** its shapes touch by 0.1 mm also with the handle left on.
- One run each; the robot did not move, so nothing but the door's model is tested.

## 2. The old kitchen (oven 033), whole job

| seed | old | new |
| --- | --- | --- |
| 300 | done | done |
| 302 | done | done |
| 303 | done | done |

Three seeds that were known to work say "not broken", not "as good as before in every run". The hardest presses on the door's handle are the same to the newton when it is opened (974, 839 and 881 N).

## 3. B and J, once each, new code

| | before (one run) | now | forecast |
| --- | --- | --- | --- |
| B, seed 401 | door jammed at 0.146 rad | Held from 12.1 to 13.6 s. The door opens to 0.38 rad, the fingers press unevenly (44 and 97 N) and slip off. It ends at 0.43 of 1.15 rad; RoboCasa's check says no. | right (45 %) |
| J, seed 409 | door creeps, arm into the door glass | Held from 11.4 to 16.4 s. **The door opens fully**, RoboCasa's check says yes. Then the hand cannot back out of the handle: torso and two arm joints are at their lower limits. Not done. | first guess wrong (the hand does get round the bar), second right (the door opens, 45 %) |

- So the 2.1 cm behind J's bar are enough. What I had written about it before (medium to low) was wrong: the finger failed there because the door was moving.
- **Slipping off a flat bar has now happened in two kitchens** with free doors, B and E. The cause is still open.
- **J is now the same case as C:** the way out is missing. The model shows it before the start.

## Against the forecast

21 ovens new: 20, as forecast. Old: 11, I had said 15. Oven 033: 3 and 3, as forecast. Whole jobs in B and J: 0 of 2, as forecast. Nothing named as "shows me wrong" happened.

## Files

`PLAN.md` (pushed before the runs), `records/door_shut.jsonl` (the 21 ovens, three ways), `records/old`, `records/new` (the eight runs), `helpers/`.
