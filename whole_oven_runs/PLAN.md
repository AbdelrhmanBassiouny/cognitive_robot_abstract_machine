# The whole oven job with all repairs: measure and forecast

Written and pushed before the first counted run, 2 January 2027.

## The question

Nobody has run all repairs together. How often does the robot now do the whole job, and where does the chain break when it does not?

## What is run

One kitchen (layout 2), PandaOmron, physics on. Six jobs in a row, each begun where the one before left the robot: door open, rack out, food onto the tray, rack in, door shut, oven on. Nothing is set by hand, and the base is never set back.

- **Code:** branch `experiment/whole-oven-with-all-repairs`: #777 (place to stand for the rack pull, on #776, #771, #770) with the food repairs (#778, #775, #774, #773, #768) merged in. No conflicts.
- **Settings:** the arm gives way, back to the start posture between the jobs, the finger limit only while the food is moved.
- **Seeds:** 300 to 314, one run each. I found no run of them in any record. All seeds are run whatever the first ones show, except for the stop rule below.
- **Time limit:** 90 minutes of computing for a run (45 in earlier counts), as every run is also filmed. Films are only looked at.
- Three runs at a time. A run that the machine stops (out of memory) is repeated and named. No other run is repeated. Nothing is repaired meanwhile.

## What counts

- **A job is done** when RoboCasa's check finds it done at its turn *and* the robot's plan ended without an error. Both are also given apart.
- **The whole job is done** when all six are done at their turn and all six checks still say so at the end.
- A plan that ends in an error ends the run; the jobs after it are not reached. A job whose check says no without an error does not end the run.
- For every run that is not done: the first thing that went wrong, from the record.
- **Presses:** the hardest press (mean over 20 ms) of the robot on the door, the rack and anything else, for each job. Named are those above 70 N, what one finger can press with and where the arm is to give way.

**Stop rule:** if the first three runs all stop at the same new fault that comes from putting the branches together, I stop and report.

## Forecast

| Job | reached, of 15 | done |
| --- | --- | --- |
| door open | 15 | 14 |
| rack out | 14 | 14 |
| food onto the tray | 14 | 8 |
| rack in | 8 | 8 |
| door shut | 8 | 7 |
| oven on | 7 | 7 |
| **whole job** | | **7** |

Anything from 4 to 9 whole jobs would not surprise me. Why: the food job was done in 6 of the 8 new runs that reached it, but seeds 213 to 222 went far worse, and in the count of 27 December half of the foods failed. The three jobs after the food worked 5 of 5 times with the start posture.

## What would show me wrong

- **The repairs do not work together:** 2 or fewer whole jobs, or the rack out fails in more than 3 of the runs that reach it.
- **The repairs win the whole job back:** 5 or more of 15. Against the 0 of 15 before that is p = 0.04 (Fisher, two-sided); the seeds differ, so the two are not compared seed by seed. With 3 or 4 it is better, but not shown.
- **The food is the weakest job:** wrong if another job loses more runs.
- **The arm that gives way does no harm to the food:** it was never on in a counted food job. Wrong if food is lost while the arm eases and the force it felt came from the weight or the lift, not from a touch.

## Known limit, before the runs

The door opens nearly the same way each time and the robot stands at the same place for the rack. So door and rack are closer to one case seen 15 times than to 15 cases. The food is what differs between the seeds.

## Correction to the rule, after 4 of 15 runs

Written 2 January, 04:31 UTC, after seeds 300 to 303 had ended. The rule asks that all six checks still hold at the end. That can never be: pushing the rack in and shutting the door undo "rack out" and "door open". What was meant, and what is counted for all 15 runs: all six done at their turn, and at the end the last four (food on the tray, rack in, door shut, oven on) still hold. Nothing else is changed. By the rule as first written every run would count as not done.
