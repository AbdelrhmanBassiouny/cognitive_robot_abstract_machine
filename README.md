# Records: why the oven rack goes back in, and a pull along its path

Data only. The results are in `experiments/doc/robocasa_road/why_the_rack_goes_back_in.md` and `pulling_the_rack_along_its_path.md` on the branches `robocasa-road/rack-pull-cause` and `robocasa-road/pull-the-rack-along-its-path`.

| Folder in `records/` | What |
| --- | --- |
| `as_it_is`, `no_turn`, `base_free`, `no_tray` | first round, seeds 60 to 64, counted |
| `whole_body` (P), `path_turns`, `path_strict_tilt`, `path_stiff_arm`, `path_door_allowed` | second round, seeds 60 to 64, counted |
| `path_room` (P + room), `old_room` (old pull + room) | third round, seeds 60 to 64, counted |
| `repaired`, `unrepaired` | the repair against the old code, seeds 70 to 79, counted |
| `test` | the new test on the old and on the new code |
| `try*` | tries before each round, seeds 90 to 93, **not** counted |

Each folder has one report (`.json.gz`) and one probe (`.probe.gz`: hand pose and joints, controller against physics, ten times a second) per seed, its log, and `exits.txt`.

The container was restarted once, while the new test ran and before any counted run of the last round. The test was started again from the beginning.

## Versions

- Rounds one to three and `unrepaired`: commit 5a77536aa, whose code equals `robocasa-road/keep-the-rack-in` at 7d168ac96. `repaired`: commit 226e79428.
- Python 3.12.3, MuJoCo 4.0.1, robosuite 5ce6643 with `robosuite_for_mujoco_4.patch`, RoboCasa 8471065, ROS Jazzy. All packages: `packages.txt`, `ros_packages.txt`.
- One machine, 4 cores, 15 GB of memory, no graphics card, three runs at a time.

## Commands

- One run: `bin/one.sh CHECKOUT FOLDER VARIANT SEED`. The variants are in `bin/variants.py`; each changes the loaded code and no file. The scripts expect this folder's `bin` at `/opt/cram/bin` and an `/opt/cram/env.sh` that activates ROS and the Python environment.
- All runs, in order: `records/queue1` to `queue4`; rounds three and four as `bin/round3.sh`, `bin/round4.sh`.
- Read them (after `gunzip -r records`): `python3 -I bin/count.py FOLDER` for the verdict and the hardest presses, `python3 -I bin/measures.py FOLDER` for the rack and the arm's touches, `python3 -I bin/probe.py REPORT FROM TO STEP` for one run over time.
