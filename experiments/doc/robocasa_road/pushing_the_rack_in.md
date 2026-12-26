# Pushing the oven rack in: measure

Written and pushed before the first counted run.

## What is counted

- **Job:** RoboCasa's `SlideOvenRack`, only the seeds where RoboCasa itself asks to push the rack in. The rack starts fully out, the oven door is open, and the rack is empty.
- **Seeds:** the first ten such seeds from 0 on: 4, 6, 7, 12, 15, 16, 18, 20, 21, 22. They were found by composing the job without running it.
- **Setting:** PandaOmron, layout 2, style 1, MuJoCo physics, collision avoidance on, the default values of `PushTheOvenRackInAction`.
- **Runs:** each seed once. A run that crashes counts as a failure. No value is changed until all ten are done.
- **Time limit:** 15 minutes of computing time for one run.

## What is written down

- **Success:** RoboCasa's own check at the end: the rack stands at 5 % of its travel or less.
- **Beside it:** whether the robot's plan ended without an error, where the rack stands, the time in the simulation, and the cause of every failure.

## What was tried before

The values were found on the seeds 100, 101, 102 and 105, which are not counted.

RoboCasa has no objects in this job. The seeds only change where the robot starts by a little, so ten seeds are close to ten repeats of one situation. A rack with a tray and food on it is measured with the first chain.

# Results

Run on 26 December 2026, after the measure was pushed. No value was changed in between.

**10 of 10 succeeded.** With ten runs that all succeed, the true rate is above 69 % with 95 % confidence (exact binomial interval, 69 % to 100 %). The interval treats the runs as independent, but they are close to repeats, so it says little about other ovens or other starting places.

| Seed | RoboCasa's check | Plan ended | Rack at the end | Time in the simulation |
| --- | --- | --- | --- | --- |
| 4 | done | without an error | fully in | 59.3 s |
| 6 | done | without an error | fully in | 51.3 s |
| 7 | done | without an error | fully in | 59.3 s |
| 12 | done | without an error | fully in | 58.4 s |
| 15 | done | without an error | fully in | 49.9 s |
| 16 | done | without an error | fully in | 50.0 s |
| 18 | done | without an error | fully in | 51.0 s |
| 20 | done | without an error | fully in | 58.5 s |
| 21 | done | without an error | fully in | 58.9 s |
| 22 | done | without an error | fully in | 51.2 s |

One run took 71 to 85 s to compute. There was no failure to explain.
