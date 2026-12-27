# Raw reports of the oven chain runs

These are the reports the robot runs wrote, unchanged. They belong to the plan `robocasa-road`. The measure and the results in words are in `experiments/doc/robocasa_road/first_chain.md` (pull request #756) and `pushing_the_rack_in.md` (pull request #755). This branch holds data only and is not meant to be merged.

| Folder | What | Runs | Commit they ran at |
| --- | --- | --- | --- |
| `jobs_alone/` | each of the four jobs by itself, seeds 0 to 4 (`food`, `rack`, `door`, `on`) | 20 | `beceae7e2` |
| `chains/` | all four jobs in one kitchen: in a row (`row`, seeds 0 to 4), with the arm folded between jobs (`fold`, 0 to 4), fresh seeds with folding (`fresh`, 30 to 34) | 15 | `beceae7e2` |
| `pushes_alone/` | pushing the empty rack in (`SlideOvenRack`), ten seeds | 10 | `8a9a36e45` |
| `start_posture/` | all four jobs on seeds 40 to 49, with and without the return to the start posture, both with the solid oven door; run on 27 December 2026 | 20 | `2e64cb37e` |
| `rack_replays/` | replays of food and rack only, of the six chains whose rack ended half-way out: how far in the rack got in the physics, and where it ended | 6, not counted | `beceae7e2` |
| `logs/` | what each run printed | 65 + 1 | |
| `footage/` | silent recordings, see the text file beside each | | |
| `helpers/` | small scripts that are not part of the code base | | |

All others ran on 26 December 2026: PandaOmron, layout 2, style 1, MuJoCo 4.0.1, robosuite 1.5.2, RoboCasa 1.0.1, collision avoidance on.

**Good to know**

- `python helpers/count_results.py` counts everything again from these files.
- `accomplished` is RoboCasa's own check. `plan_failure` is the error that ended the robot's plan, if there was one.
- `moved_joints` holds every kitchen joint that moved. The toaster's lever and the fridge part `Handle001` move by themselves, also when the robot stands still.
- The ten pushes were run by `helpers/count_push.py`, which printed one line of results. The files in `pushes_alone/` are that line, taken from the logs.
- `fresh_33` was run twice. The first try was stopped by the machine for lack of memory and has no report; its log is `logs/fresh_33_first_try_out_of_memory.log`.
- In the simulation the oven door has no glass, so it shuts through a rack that sticks out. "Door shut: yes" after "rack in: no" would not happen in a real kitchen.
