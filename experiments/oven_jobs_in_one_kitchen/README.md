# Oven jobs in one kitchen

## The question

We want a robot that does many jobs in one kitchen without a reset and damages nothing.
The planned first chain is `OpenOven`, `PickPlaceCounterToOven`, `CloseOven`,
`PreheatOven`. Before chaining we must know how reliable each job is alone. Otherwise a
weak job cannot be told apart from an effect of the chain.

This branch starts at commit `5c788b1e00` of the public branch `robocasa-experiments` of
Tom Schierenbeck's fork. It is an experiment and is never merged.

## The measure, written down before the first run

| What | Value |
|---|---|
| Jobs | `OpenOven`, `PickPlaceCounterToOven`, `CloseOven`, `PreheatOven` |
| Robot | PandaOmron |
| Simulation | MuJoCo physics on, collision avoidance on (the default) |
| Kitchen | layout 2 and style 1 (the defaults of the job classes) |
| Seeds | 0, 1, 2, 3, 4 |
| Runs | each job once per seed, each in a new process with its own new kitchen: 20 runs |
| Command | `run_task.py NAME --robot panda_omron --physics --seed N --database sqlite:///...` |
| Success | RoboCasa's own success check, asked by the branch's `RoboCasaJudge` after the last motion (exit code 0) |

Rules:

- Nothing is tuned, and no job's code is changed to make a run pass. A change that is
  only needed to make the code run on this machine is allowed. It is listed and explained
  below.
- Every run counts once. A failed run is not repeated to get a better number.
- Exit code 2 (RoboCasa says no) and exit code 1 (an exception) both count as not done.
  They are shown apart, because the reason differs.
- A run may take 60 minutes of real time. A longer run is stopped and counts as not done.
- Only a run that the machine itself ended (out of memory, disk full, machine restarted)
  is run again with the same seed. Both runs are then shown.
- A trial run to test the setup is only counted if it used exactly the command above and
  the setup did not change after it.
- For each run we save the kitchen (fixtures, objects, start pose of the robot), because
  the same seed can give another kitchen. `PYTHONHASHSEED=0` is set for every run, so
  that the order of Python sets does not change between processes.
- The success count is reported with the exact (Clopper-Pearson) 95 % interval.

What the numbers can and cannot say: five runs are few. 5 of 5 gives an interval from
48 % to 100 %, and 3 of 5 one from 15 % to 95 %. So this finds jobs that are clearly weak.
It does not measure a reliable job exactly.

What would change the plan:

| Result | What follows |
|---|---|
| A job is done in 0, 1 or 2 of 5 | Too weak for a chain. The job is repaired or replaced first. |
| A job is done in 3 of 5 | The chain may be built, but this job needs more seeds first, to have a rate the chain can be compared with. |
| Every job is done in 4 or 5 of 5 | The chain is built next. |
| A job fails every time with the same exception | First check if this machine or a version is the cause, before calling the job weak. |
| `OpenOven` or `CloseOven` is done in 3 of 5 or less | This disagrees with the notes on the branch (40 of 40 trials, and seeds 0 to 4). The setup is compared with the original one before anything else is built. |

## Extra runs, written down before they started

All five runs of `PickPlaceCounterToOven` ended with exit code 1. The motions had ended
without an exception, but then the run record could not be saved, and the program stopped
before it printed RoboCasa's verdict. So the 20 runs do not say if this job works.

To learn that, the job runs once more for seeds 0 to 4, with the same command but without
`--database`. Nothing else changes and no code changes. These five runs are shown apart
and never replace the five counted ones. The rules above hold for them too.
