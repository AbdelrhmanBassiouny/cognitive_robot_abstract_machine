# Opening the door, pulling the rack out, and the stand for the push

Raw reports, unchanged. The measure and the results in words are in `experiments/doc/robocasa_road/open_door_and_pull_rack.md` on branch `robocasa-road/open-door-and-pull-rack`. Data only, not meant to be merged.

| Folder | What | Seeds | Commit |
| --- | --- | --- | --- |
| `door_open/` | open the shut door | 60 to 69 | `2817c29056` |
| `rack_out/` | pull the rack out | 60 to 64 | `2817c29056` |
| `stand_as_it_is/` | food, fold the arm, push the rack in | 40 to 49 | `2817c29056` |
| `stand_corrected/` | the same with the corrected stand | 40 to 49 | `7f2fe6a1a5` |
| `not_counted/` | one try of each job | 70 | code as in `2817c29056` |

PandaOmron, layout 2, style 1, MuJoCo 4.0.1, numpy 2.2.6, robosuite 1.5.2 (git `5ce6643`), RoboCasa 1.0.1 (git `8471065`), 27 December 2026, three runs at a time. robosuite needed a small patch to start with MuJoCo 4: `robosuite_for_mujoco_4.patch`.

Run from a checkout of the commit named above:

```
S=experiments/scripts/robocasa_atomic_tasks/run_oven_chain.py
python $S report.json --seed 60 --time-limit 2700 --jobs "door open"
python $S report.json --seed 60 --time-limit 2700 --jobs "rack out"
python $S report.json --seed 44 --time-limit 2700 --jobs "food onto the tray" "rack in" --park-between-jobs
```

From the folder `helpers/`: `python count.py ../door_and_rack/rack_out` counts, `python story.py ../door_and_rack/rack_out/rack_60.json` tells what moved and touched, `python stands.py ../door_and_rack/stand_corrected` lists the stands.
