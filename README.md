# Runs behind "why the food job fails"

The page is `experiments/doc/robocasa_road/why_the_food_job_fails.md` on branch `robocasa-road/why-the-food-job-fails`. No repair is built.

- `forecast.md`: every forecast, each pushed before its runs, and how it came out.
- `analysis.yaml`: the analysis step by step, causes that turned out wrong included.
- `records/all_trials.txt`: one line per run (52). `records/trials`: each run step by step, with finger positions, touches and, in later runs, the fingers' set points and forces (`drive`).
- `records/logs`: the output. `done.log` lists the calls: 143 is one stopped on purpose (seed 208, change F), 1 is the second start of seed 212, which ended at the oven door.
- `records/food_facts.json`: food, plate and sizes per seed.
- `bin`: the scripts. `food_trials.py` names the changes A to G at its top; `drive.py` prints set points, `food_show.py` the steps. They ran on commit 447c4ddf5.

The 40 runs explained are the food runs on branch `experiment/back-off-while-there-is-room-runs`. In every run the base was set back by hand before the rack pull.
