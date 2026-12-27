# Does the rack push repeat, and can the robot keep the rack in?

Raw reports, unchanged. The measure and the results in words are in `experiments/doc/robocasa_road/keep_the_rack_in.md` on branch `robocasa-road/keep-the-rack-in`. Data only, not meant to be merged.

| Folder | What | Seeds | Commit |
| --- | --- | --- | --- |
| `A1_return_old_stand/` | food, return to the start posture, rack in | 40 42 43 44 49 | `2817c29056` |
| `A2_return_old_stand_again/` | the same again | same | `2817c29056` |
| `A3_return_corrected_stand/` | the same with the corrected stand | same | `6f78b2e043` |
| `A4_whole_chain/` | all four jobs, return, old stand | same | `2817c29056` |
| `B1_no_return_old_stand_unrepaired/`, `B1_round_2/`, `B1_round_3/` | food, fold the arm, rack in | same | `2817c29056` |
| `B2_no_return_old_stand_keeps_rack_in/`, `B2_round_2/`, `B2_round_3/` | the same with the repair | same | `73345b26fe` and `helpers/old_stand.patch` |
| `B3_no_return_corrected_stand_keeps_rack_in/` | the same with the corrected stand | same | `73345b26fe` |
| `C_rack_starts_half_out/` | pull the rack out, starting half out | 60 to 64 | `2817c29056` |

`exits.txt` lists the runs in the order they ended; 1 means the plan ended with an error. One further run, seed 70, was only to see that the machine works and is not counted.

PandaOmron, layout 2, style 1, MuJoCo 4.0.1, numpy 2.2.6, Python 3.12, robosuite 1.5.2 (git `5ce6643`) with `robosuite_for_mujoco_4.patch`, RoboCasa 1.0.1 (git `8471065`), ROS 2 Jazzy, 4 processor cores, 27 December 2026, three runs at a time. All packages: `packages.txt`, `ros_packages.txt`. ROS also needs the message packages `json_msgs`, `pr2_controllers_msgs`, `robokudo_msgs` and `griplink_interfaces`; `.github/docker/setup_workspace.py` in the code names their sources.

From a checkout of the commit named above, with its `experiments/src` first on `PYTHONPATH` and `CRAM_ORM_BUILD=never`:

```
S=experiments/scripts/robocasa_atomic_tasks/run_oven_chain.py
python $S report.json --seed 40 --time-limit 2700 --jobs "food onto the tray" "rack in" --start-posture-between-jobs   # A1 to A3
python $S report.json --seed 40 --time-limit 2700 --start-posture-between-jobs                                         # A4
python $S report.json --seed 40 --time-limit 2700 --jobs "food onto the tray" "rack in" --park-between-jobs           # B
python PATH_TO/helpers/run_half_out.py report.json --seed 60 --time-limit 2700 --jobs "rack out"                      # C
```

`helpers/queue.sh` and `helpers/queue2.sh` are the exact lists of runs. Do not put the helpers beside a clone of RoboCasa: the folder name hides the package.

Counting, from this folder:

```
python -I helpers/count.py A1_return_old_stand                               # every job: checks, end state, damage, presses
python -I helpers/pushes.py B*                                               # when the rack went in and out
python -I helpers/same.py A1_return_old_stand A2_return_old_stand_again      # where two recordings part
python -I helpers/ending.py C_rack_starts_half_out/seed_61.json 10 1         # a run second by second
```
