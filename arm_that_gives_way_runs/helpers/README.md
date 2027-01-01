# How the runs were made

`one.sh CHECKOUT FOLDER VARIANT SEED --jobs JOB...` makes one run; `many.sh` makes every variant on every
seed. `variants.py` and `servo_variants.py` hold the one change each variant makes. `press.py` records
every press between robot and kitchen every 20 ms. `table.py FOLDER...` prints one line per run,
`read.py FOLDER... --steps` the hardest press in each step, and `look.py` the motors over time.

`env.sh` names the folders of the machine the runs were made on. Kitchen, simulator and versions are those of
`experiment/rack-pull-cause-runs`.

`side_view.py` moves the camera of the film from the robot's head to beside its hand; `run.py` uses it when
`SIDE_VIEW` is set. `summary.py FOLDER` prints one line for each way in a folder. `t.sh` runs tests.
