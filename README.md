# Records: the whole oven job, from a closed oven

Data only. The results are in `experiments/doc/robocasa_road/whole_oven_chain.md` on the branch `robocasa-road/whole-oven-chain`.

| Folder in `records/` | What | Counted |
| --- | --- | --- |
| `whole_chain` | the 15 chains, seeds 40, 42, 43, 44, 49 (A) and 100 to 109 (B) | **yes** |
| `rack_out_alone`, `last_four_jobs` | the parts alone on the same seeds | only as the comparison |
| `moved_by_hand` | the chain with the base set back by hand before the rack pull | only as a test of the cause |
| `try`, `try_moved`, `check_rack_alone` | tries on seed 2, and a check of the setup on seeds 70 and 72 | no |
| `video_whole`, `video_moved` | the replays with a camera | no |

Each folder has one report per seed (`.json.gz`), its log and `exits.txt`. No counted run was repeated.

## Versions

- Code: commit `226e79428` of pull request #765; the commits after it change documents only.
- Python 3.12, MuJoCo 4.0.1, robosuite 5ce6643 with `setup/robosuite_for_mujoco_4.patch`, RoboCasa 8471065, ROS Jazzy. All packages: `setup/packages.txt`, `setup/ros_packages.txt`.
- One machine, 4 cores, 15 GB of memory, no graphics card, three runs at a time.

## Commands

- Setup: `setup/setup.sh` and `setup/env.sh`, then `bin/assets.py` for the kitchen assets (23 GB) with `~/robocasa-assets` linked to them, and a colcon workspace with `cram_ros2_packages` and `pr2_controllers_msgs`. The scripts expect `bin` at `/opt/cram/bin`.
- All counted runs and the parts alone: `bin/round_whole.sh`. The test of the cause: `bin/round_moved.sh`. The videos: `bin/round_videos.sh`.
- Read them: `python3 -I bin/table.py records/FOLDER` for one line per seed, `python3 -I bin/count_whole.py records/FOLDER` for every job, `python3 -I bin/compare_pulls.py 10 REPORT` for one rack pull over time.
