# Runs behind the repair of the way back

Raw records for draft pull request 768; the results page is `experiments/doc/robocasa_road/backing_off_while_there_is_room.md` on branch `robocasa-road/back-off-while-there-is-room`.

- `analysis.yaml`: the analysis step by step, causes that turned out wrong included.
- `records/counted`: the 168 counted runs (`old` = f0519f600, `new` = 3076fb0c3) and the 36 follow-up runs (`changed` = 447c4ddf5; `old` with seeds 2 and 3). `sum_all.txt` has one line per run, `summary.json` the same as data.
- `records/first_round`: a first round at the sink that is not counted, since the repair was changed after it.
- `bin`: the scripts. `measure.py` starts a run and takes the distances and presses down.

In every food run the base was set back by hand before the rack pull.
