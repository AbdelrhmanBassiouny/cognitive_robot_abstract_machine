# Two questions, with a forecast written before the runs

## A. Same seed, another place for the robot

Three tests of turning the spout find the robot at one of two places, 20 cm apart, with the same seed.

**What I already know.** My earlier records hold the answer for one order each. In the spout kitchen (layout 1, seed 0) the
robot stands at x 1.101 when RoboCasa takes the counter tops in the order it found them, and at 1.301 in the reverse order.
So my sentence "the robot's start was the same in every sink kitchen" was wrong for that kitchen. It held for the other three
I looked at.

**The check.** 12 fresh starts each, composed only: today's code without and with the self-avoidance rule, each without and
with #780 merged locally. 48 starts.

| Forecast | |
| --- | --- |
| with #780 all 24 starts give one place | 95 % |
| without #780 both places appear in the 24 starts | 90 % |
| the place always goes with the order of the counter tops | 95 % |
| a new pull request is needed | 5 % |

## B. Kitchen G (layout 9, style 1, seed 406)

On 1 January the code 83386d8a3 did the job in one run with this seed and failed in another, in the rack job. Today's code fails
while closing the door, each time.

**The runs.** The 1 January code plus one change at a time. #779 (same collision order) is always there, because without it two
runs of the same code part by chance. At most 8 whole runs, 3 at once.

1. 1 January code + #779
2. the same + #783 (the door keeps its own solid shapes)
3. the same + #781 (handles made of boxes)
4. today's code, to see the failure here
5. to 8. depend on the first four: the 1 January code without #779 if run 1 fails, or a changed start

Before them, composed only: does the order of the counter tops change the start of kitchen G too?

| Forecast: what makes it fail each time | |
| --- | --- |
| #779: nothing got worse, it only fixes which of the possible ends one gets | 45 % |
| #783, the door's solid shapes | 35 % |
| the start place | 8 % |
| #781, the handle | 4 % |
| something else | 8 % |
| it is little room and not a fault of the change | 75 % |
| run 4 fails at closing the door | 85 % |

## After the first three runs

All three fail, run 1 included, so neither #783 nor #781 is needed for the failure. It is the failure the 1 January code already had
in its second run: in the rack job, while the hand is drawn off the rack's bar, the forearm lies on the open door.

Runs 5 to 7: the unchanged 1 January code (83386d8a3, no fixed order) three more times with seed 406. Is it a job that mostly worked?
Forecast: 1 of 3 done (none 35 %, one 35 %, two or three 30 %); each failure is the same touch 80 %.
