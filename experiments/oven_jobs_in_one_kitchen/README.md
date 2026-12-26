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

## Results

**The robot did every job in every seed we could judge.** But by the rule written down
before, `PickPlaceCounterToOven` counts as 0 of 5, because the program crashed while
saving its run record. In the five extra runs without a record it worked 5 of 5 times.

The 20 counted runs. Each cell shows the result and the time of the whole program:

| Job | seed 0 | seed 1 | seed 2 | seed 3 | seed 4 | Done | 95 % interval |
|---|---|---|---|---|---|---|---|
| `OpenOven` | done, 118 s | done, 150 s | done, 142 s | done, 140 s | done, 138 s | 5 of 5 | 48 to 100 % |
| `PickPlaceCounterToOven` | crash, 278 s | crash, 268 s | crash, 260 s | crash, 275 s | crash, 258 s | 0 of 5 | 0 to 52 % |
| `CloseOven` | done, 159 s | done, 145 s | done, 149 s | done, 154 s | done, 148 s | 5 of 5 | 48 to 100 % |
| `PreheatOven` | done, 183 s | done, 174 s | done, 170 s | done, 176 s | done, 167 s | 5 of 5 | 48 to 100 % |
| All | | | | | | 15 of 20 | 51 to 91 % |

The five extra runs, not counted above (no `--database`):

| Job | seed 0 | seed 1 | seed 2 | seed 3 | seed 4 | Done | 95 % interval |
|---|---|---|---|---|---|---|---|
| `PickPlaceCounterToOven` | done, 244 s | done, 234 s | done, 247 s | done, 242 s | done, 208 s | 5 of 5 | 48 to 100 % |

The object was corn, steak, corn, eggplant and eggplant. The kitchens of the extra runs
hold exactly the same values as those of the counted runs. The first `OpenOven` run was
alone on the machine, all others ran two at a time.

**What went wrong in the five crashes.** All five ended with the same last exception:
`ClassNotSerializableError: Class 'method' cannot be serialized`. The robot had finished
all motions without an exception, and RoboCasa had been asked. Then `run_task.py` stored
the run, plan included. The plan holds a step that checks if two bodies touch
(`LowerTheToolUntilTouchingAction` in `skills.py`). That step keeps a Python method in the
field `function`, and the serializer cannot write a method. The program stopped before it
printed the verdict, so the verdicts of these five runs are lost.

This is a fault in the branch and not in this machine: a small test shows that the
serializer refuses every Python method. We did not repair it, because the task was to
change no code. Until it is repaired, this job can only be run without a run record.

**Beside the notes in the branch's commits:**

| Job | Notes | Here |
|---|---|---|
| `OpenOven` | 40 of 40 trials on seeds 0 to 4 | 5 of 5, agrees |
| `CloseOven` | succeeds on seeds 0 to 4, about 60 s each | 5 of 5, agrees, but 90 to 104 s each |
| `PreheatOven` | succeeds, no rate | 5 of 5, agrees |
| `PickPlaceCounterToOven` | solved in physics, no rate | motions 5 of 5 without a record; crash 5 of 5 with one |

The notes were written from 25 November to 3 December. The branch was merged with the
main line several times after that. We do not know the versions or the machine used there.
The longer times are likely from this slower machine and two runs at a time, but we did
not test that. No success or failure here points to this machine or a version.

**Limits.**

- Five runs per job are few. Even 5 of 5 allows a true rate of only 48 %.
- The seeds differ little. All use one kitchen with the same oven. For the door jobs
  mostly the robot's start place changes, and for `PreheatOven` only that, by about
  15 cm.
- RoboCasa's check only looks at the goal. Nobody checked if something was damaged.
- The jobs were run alone. This says nothing yet about a chain.

**What follows by the table above.** `PickPlaceCounterToOven` failed every time with the
same exception, so the cause had to be checked first. It is the saving, not the job. With
that, all four jobs are strong enough to build the chain. The chain first needs the two
missing rack jobs described below, and pulling the rack out is the weak point.

**Where the data is.** `results/run_logs_and_kitchens.tar.gz` holds the log, the ending
and the kitchen of all 25 runs. The run databases (867 MB together) are only on the cloud
machine and are lost when it ends. A new run makes them again.
`results/pick_place_counter_to_oven_seed_0.mp4` shows one more run of this job, about one
minute long. It also succeeded, and it is in neither table.

## The set-up

| What | Value |
|---|---|
| Machine | cloud container, 4 processor cores, 15 GB memory, no GPU, Ubuntu 24.04, ROS 2 Jazzy |
| Python side | Python 3.12, MuJoCo 4.0.1, numpy 2.2.6, scipy 1.18.1, torch 2.16.0 (processor only), jax 0.12.2, casadi 3.7.2 |
| robosuite | fork `sorinar329/robosuite`, branch `mujoco4`, commit `0799a3b4a4` |
| RoboCasa | 1.0.1, commit `8471065`, with one changed line, see below |
| RoboCasa's assets | textures, fixtures, `lightwheel` and `objaverse` objects, generated textures |
| Environment | `MUJOCO_GL=egl PYTHONHASHSEED=0 CRAM_ORM_BUILD=never ROS_LOCALHOST_ONLY=1` |
| Runs at once | two (one run needs about 5.5 GB at its peak) |

Installing took about 15 minutes. `results/versions.md` holds all package versions.

What we changed only to run it here or to record it:

1. In RoboCasa's `counter.py`, `list(set(valid_geoms))` became
   `list(dict.fromkeys(valid_geoms))`. The order of a set could differ between processes,
   so the same seed could give another kitchen. This can also make our kitchen for a seed
   differ from the one on the original machine.
2. `run_saving_the_kitchen.py` writes the composed kitchen to a file and then runs the
   branch's `run_task.py` unchanged. `run_series.py` starts the runs and notes how they
   end.
3. Installed with `uv pip install` and the processor-only torch instead of `uv sync`, to
   save disk space. So the versions are the newest allowed ones, not locked ones.
4. Not installed: `drake`, `mink`, `usd-core`, `franka_msgs`, `griplink_interfaces`, and
   RoboCasa's `aigen` objects. The branch's loader leaves the `aigen` objects out itself.

No code of the jobs, the robot's skills or the loader was changed.

## What the chain in one kitchen needs

This part comes from reading the code. Nothing here was run.

**Which kitchen holds all four jobs.** All four use the oven of layout 2, style 1. The
shared kitchen of the branch `experiment/five-jobs-one-kitchen` (`shared_kitchen.py`) can
join the fixtures and objects of several jobs, and the loader accepts any registered job
name. Two things must be fixed for these jobs:

- `OpenOven` and `CloseOven` each put their own tray with an object into the oven, on the
  same rack where `PickPlaceCounterToOven` puts its tray. Only the last tray may stay.
- Each job prepares the scene in its own way: `OpenOven` closes the door, the other two
  open it, and `PickPlaceCounterToOven` also slides the rack fully out. In a shared
  kitchen the last one wins. The start must be set on purpose: door closed, rack in.

**Does it start with a closed oven?** The saved kitchens show it: `OpenOven` and
`PreheatOven` start with the door closed. `CloseOven` starts with the door open, and
`PickPlaceCounterToOven` with the door open and the rack out. A shared kitchen must set
the start itself, see above.

**Two jobs are missing between the four.** This is the largest gap:

- After `OpenOven` the rack is still inside. `PickPlaceCounterToOven` expects it fully
  out, and its code relies on that. So the rack must be pulled out. The branch has an
  action for this, but its commit notes report only 6 of 64 trials as one plan, and 29 of
  64 step by step.
- Before `CloseOven` the rack must be pushed in, or it stands in the door's way.
  `SlideOvenRack` can push, but we found no success rate for it.

A way around the weak pull is to start as RoboCasa's own long job `OvenBroilFish` does:
door open and rack out. The chain is then: put the food on the tray, push the rack in,
close the door, set the heat. `OpenOven` would be left out.

**Does splitting off the door's handle disturb the others?** `OpenOven` and `CloseOven`
split the handle from the door before the physics starts, so it must be done once, at the
start, for the whole chain. It changes only our world, not RoboCasa's copy that the check
reads. The door gets new collision shapes (up to 32 pieces for the door and 32 for the
handle). `PickPlaceCounterToOven` and `PreheatOven` were never tried with them, so each
should first be run alone with a split handle.

**The run record.** A chain with `PickPlaceCounterToOven` cannot be stored until the save
error above is repaired.

**Between jobs.** Each job was written for RoboCasa's start pose. In a chain the arm must
be parked and the robot must stand free before the next job. The places to stand are
worked out from the robot's start pose, which RoboCasa chooses for one job only.

**How each job's check can be asked.** `RoboCasaEpisode.executed` can hold several jobs in
one running simulation. RoboCasa's check is then asked through each job's own view of the
shared kitchen (`OwnView`), after the whole state was copied over. `OpenOven` must be
asked right after its job, because `CloseOven` undoes it. The other three can be asked
after their job and again at the end. `PickPlaceCounterToOven` also wants the gripper to
be far from the object.

**Where the damage check can attach.** Every physics step goes through
`BaseSimulator.step`, which calls `simulator.read_data_from_simulator` right after
`mj_step`. The world's synchronizer already replaces that method. A wrapper around it can
call `Recorder.watch` of `room.py` with the simulator's model and data, with no change to
the jobs. The limits in `signs.py` (`Rules`) need no simulator and can be used as they
are. Still to do: names must be matched (our MuJoCo model is built from our world, not
from RoboCasa's), split parts must be counted as their old part, the door, rack and knob
a job is meant to move must be excused, and it was only tried on MuJoCo 3.9.0.
