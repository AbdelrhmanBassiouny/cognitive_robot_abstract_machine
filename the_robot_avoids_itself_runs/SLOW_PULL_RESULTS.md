# Does a slow pull open B's door? Results

2 January 2027. The forecast is in `PLAN.md`, written before. The same code and the same way as before; only the speed asked of the door goes from 2 rad/s (it reaches about 1) to 0.2 rad/s. RoboCasa's model is as it was. The speed is set in the run helper `helpers/slow_door.py`, not in the repository.

**Yes. Pulled slowly, B's door opens fully, both times, with the grip as it is. The next step, pulling out the rack, then fails both times, because the hand touches the oven.**

| | B, normal speed | B, slow (two runs, identical) | G, slow |
| --- | --- | --- | --- |
| door, of the full angle | 0.435 of 1.15 rad | **1.151 of 1.15 rad** | 1.052 of 1.05 rad |
| fastest turning of the door | 1.02 rad/s | 0.24 rad/s | about 0.2 rad/s |
| most force at the handle | about 250 N | **150 N**, between 0.35 and 0.49 rad | 76 N |
| hand off its place on the handle | slides off at 0.38 rad | at most 6 mm, at 0.5 rad, where the door rubs | not looked at |
| time to open | does not | 7.2 s | 6.9 s |
| after that | | rack: the hand goes 1.3 mm into the oven | rack and food done; closing the door: forearm 1 mm into the door |

- The two runs in B are the same to the last digit. So they are one result, not two. They say nothing about how often it works from other starts.
- 150 N is what the door alone was found to need at this speed (67 N m over 0.44 m). The door model told it beforehand.
- After the rubbing the force goes down, and rises again to 143 N near the end, where the arm carries the heavy door.
- G's failure while closing also happens at normal speed, see `BACK_OFF_RESULTS.md`. It is not caused by the slow pull.
- The rack step in B had never been reached before. Why the hand touches the oven there is not looked into.

## Forecast

| Question | Forecast | Result |
| --- | --- | --- |
| B opens fully at least once in two runs | 55 % | yes |
| B opens fully both times | 45 % | yes, but it is the same run twice |
| most force in B while it rubs | 180 N, between 140 and 230 | 150 N |
| the hand stays within 10 mm up to 0.57 rad | 60 % | yes, 6 mm |
| the job still fails later, on the robot's own base | 35 % | it fails later, but on the oven, at the rack |
| G still opens | 92 % | yes |

## How could the robot decide by itself to slow down?

Nothing of this is built. All three need one thing first: the speed is a field of the door's motion goal (`JointPositionList.cruise_velocity`), and the opening action does not pass it on. It needs a parameter there.

| | What it uses | What it needs | Weak point |
| --- | --- | --- | --- |
| **Know it before** | the door turned once in the model, looking for touches with its own oven | the door's own shapes checked against its oven's, and the torque at two speeds from the physics model, as `helpers/own_door.py` does | needs a physics model that is right. Touching alone is no sure sign: J and F touch and open anyway |
| **Feel it at the fingers** | the force at the handle, or how far the door lags behind what is asked | a force reading during the pull, and a speed that can change while the motion runs | must react quickly: at normal speed there are about 0.2 s between the first rubbing (0.28 rad) and the slip (0.38 rad) |
| **Always pull slowly** | nothing | only the parameter | about 6 s more for each door |

Always slow is the simplest and would have been enough here. Feeling works best when the pull also starts slowly and gets faster only while the force stays low: then a late reaction does no harm.

## Raw records

All three runs are in `records/slow`, see `records/README.md`. Nothing of them is missing.
