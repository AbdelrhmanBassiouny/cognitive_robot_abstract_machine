# Runs behind the three repairs of the food job

The page is `experiments/doc/robocasa_road/three_repairs_of_the_food_job.md` on branch
`robocasa-road/close-until-both-fingers-press`. The repairs are pull request #774, #775 and the one stacked on #775.

- `forecast.md`: both forecasts, each pushed before its runs, and how they came out.
- `analysis.yaml`: the analysis step by step, causes that turned out wrong included.
- `records/before`: without the repairs, code `ff90c9593`. `records/with`: first version, `d689c83db`.
  `records/with2`: final version, `6287a4946`. `records/first207`: a first start of seed 207 that ended at the oven door.
- In each folder `SEED_base.json` is the run step by step, `SEED.log` its output and `SEED.code` the code it loaded. A
  seed without a JSON file ended at the door or the rack, before the food job.
- `shared_changes`: do two of the changes break other jobs? `forecast.md`, `result.md`, records and scripts.
- `same_seed`: why the same task and seed can give another food, and who is hit. `result.md`, records and scripts.
- `same_run`: why two runs in the same kitchen part, and that a fixed order of the collision pairs stops it. `forecast.md`, `result.md`, records and scripts.
- `bin`: the scripts. `repair_trial.sh VERSION SEED` does one run, `repair_show.py` and `food_show.py` print the steps.

In every run the base was set back by hand before the rack pull.
