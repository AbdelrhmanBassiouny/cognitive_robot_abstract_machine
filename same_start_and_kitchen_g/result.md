# The robot's start, and kitchen G

## A. Same seed, another place: it is the cause #780 repairs

RoboCasa puts the counter tops in an order that changes from start to start (`counter.py`, line 813). In the spout kitchen that
order decides which random numbers are left for the robot's place.

| 12 starts each, composed only | place x 1.101 | place x 1.301 (the bad one) |
| --- | --- | --- |
| today's code | 2 | 10 |
| today's code with the self-avoidance rule | 6 | 6 |
| today's code, with #780 | 12 | 0 |
| with the rule and #780 | 12 | 0 |

- The place followed the order of the tops in all 24 starts without #780. #780 always gives the good place.
- The rule does not matter. Without #780 the order follows places in memory, so how often the bad place comes depends on what
  else the program loaded. That is why one set of counts had 2 of 12 without the rule and 15 of 16 with it, and mine 10 and 6.
- No new pull request is needed. Not done: the three spout tests themselves with #780.
- Correction: I wrote earlier that the robot's start was the same in every sink kitchen. That was wrong for this one.

## B. Kitchen G: none of the changes broke it

**It is not the closing of the door.** All the failed runs in the table stop in the job before, pushing the rack in, and all but one
in the same step: the rack is in, the hand is drawn off its bar, and the forearm comes to lie on the open door. The 1 January code
failed in just this way in its second run that day.

| Code, seed 406 | Runs | Done |
| --- | --- | --- |
| 1 January (83386d8a3) | 5 (2 then, 3 now) | 2 |
| the same + #779 | 1 | 0 |
| the same + #779 + #783 | 1 | 0 |
| today: #779, #783 and #781 | 5 (4 stored, 1 now) | 0 |
| today with the rule, with or without its repair | 6 stored | 1 |

- **"0 of 4" is one run, seen four times.** The four stored runs are equal in every number, and my run today equals them too.
  #779 makes a run repeat, so a count over one seed no longer says how often a job works. It needs other seeds.
- **#781 changes nothing here:** with and without it the report's times and the touch are the same to the last digit.
- **#783 is not the cause:** the failure comes without it too. Measured on eight stored runs, the forearm is as near to the door with the
  old solid shapes as with the new, to 0.01 mm. #783 only changes the run on the way there.
- **The start is the same:** there is one counter top to choose from, and both orders give the same place.
- **#779 is the change after which it fails each time,** but it is no fault of it: it picks one of the ends that were possible before.
  I can not rule out that the fixed order is a little worse than a random one; one run does not show that.

**How little room there is.** Drawing the hand off brings the forearm about 95 mm nearer to the door. The done runs began that
step 104 to 106 mm away and passed with 9 to 11 mm. The runs that touched began it 82 to 95 mm away. What decides is how the arm
stands after the push.

Of the three new 1 January runs, one was done, one was the known touch, and one stopped with the gripper 1 mm in the oven's body,
in the same job.

**Runs with the rule still differ from each other,** although #779 is in them: 74.70, 73.53, 73.52 and 75.60 s for the rack pull.
Some pairs are equal, so there seem to be a few possible orders. A likely place is the order of the robot's own pairs, which #779 left
by random body id. Not checked.

## Forecasts

A: all right. B: run 4 fails, right, but not at closing the door. #779 as the change, 45 %, and little room rather than a fault, 75 %:
both right. One of three 1 January runs done: right. Each failure the same touch, 80 %: wrong, one was another.

6 of the 8 runs used. `bin/` the scripts, `records/starts` the starts, `records/runs` the whole runs, `records/clearance.jsonl` the
distance between forearm and door (joints of the recorded runs put into the model, off by at most 0.2 mm).
