# Raw records of the runs of 2 January 2027, after the wider tests

`.json.gz` is the report of a run, `.press.gz` forces, door angle and hand at each physics step, `.events.gz` what was touched, `exits.txt` how each run ended (0 is done).

| Folder | What | Code |
| --- | --- | --- |
| `slow/` | slow pull: B is seed 401 (twice), G is 406 | `851cddc4ad` and `helpers/slow_door.py` |
| `after_repair/rule_and_repair/` | G (406) three times, old kitchen (300) once | `851cddc4ad` |
| `after_repair/rule_alone/` | G twice | `22d5c11e00` |
| `after_repair/old/` | G four times | this branch |
| `back_off/back_*` | back-off at the sink, three recordings each, `helpers/back_off.py` | base `5c788b1e00`, itself `08eb18b524` |
| `back_off/hot_*` | the same step without recording, `helpers/hot_water.py` | the same two |
| `tests/two_*`, `three_*`, `rc_*` | repeated and wider tests before the repair | the same two |
| `tests/four_*`, `rf_*` | the same after the repair | base `5c788b1e00`, itself `24c42b2cc0`, stall (repair alone) `3b2fccb086` |
| `spout_starts/spout_*` | the spout tests, 6 times each | base `5c788b1e00`, itself `24c42b2cc0` |
| `spout_starts/starts.jsonl` | where the robot starts | named in each line |

`851cddc4ad` and `22d5c11e00` are on the branch `experiment/rule-and-repair-run-code`. Kitchen G with the rule alone, the one run that worked, is `whole/new/seed_406`.

## Not kept

- **Back-off:** the recorder held every tick in memory and printed only the changes of state, about 13 samples of the near pairs, and the least distance. The full series is gone.
- **Spout starts:** `starts.jsonl` was written down afterwards from the printed output of the scripts; there is no log file. In the six repeats of the tests the robot's place was not recorded. There it follows only from whether the tests found the hand in the sink.
- **Tests:** only the last lines of each output, up to 400, were kept. Of the wider tests only the list of passed and failed is kept. One old-code output of `hot_*` (number 4) is missing.
- **Kitchen G:** three runs were killed for lack of memory because I ran tests beside them. They were thrown away and run again, and count nowhere.
