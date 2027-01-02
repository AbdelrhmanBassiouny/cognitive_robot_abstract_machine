# The whole oven job with all repairs: 12 of 15

On 15 new seeds (300 to 314) the robot did the whole job in **12 of 15** runs: open the oven, pull the rack out, put the food on the tray, push the rack in, shut the door, turn the oven on. Nothing was set by hand. Before the repairs it was 0 of 15 (other seeds). The chance that luck alone makes such a difference is below 1 in 10 000 (Fisher, two-sided). With 15 runs the true rate may lie anywhere from 52 to 96 %. I had forecast 7.

| Job | reached | RoboCasa's check | no error of ours | done | forecast |
| --- | --- | --- | --- | --- | --- |
| door open | 15 | 15 | 15 | 15 | 14 of 15 |
| rack out | 15 | 15 | 15 | 15 | 14 of 14 |
| food onto the tray | 15 | 12 | 12 | 12 | 8 of 14 |
| rack in | 12 | 12 | 12 | 12 | 8 of 8 |
| door shut | 12 | 12 | 12 | 12 | 7 of 8 |
| oven on | 12 | 12 | 12 | 12 | 7 of 7 |

RoboCasa's check and our own error agreed in every job. In all 12 runs the last four jobs still held at the end.

## The three that failed

The chain breaks only at the food. Each time the robot noticed and said why.

| seed | first thing that went wrong |
| --- | --- |
| 301 | Food too wide: 88 mm on its narrowest side, the gripper opens 79 mm. Known before the hand moved. |
| 308 | The same, 91 mm. |
| 309 | The fish slipped out as the hand rose. Both fingers had touched it, with 9 and 14 N, but above its widest part, so they pushed it down as well as together; 0.05 s after the hand began to rise it was gone from the fingers. (Corrected: I first wrote that the hand did not lift. It rose 10 cm, without the fish, and then the robot noticed.) |

So of the 13 foods that fit, 12 were done. No food was lost while it was carried.

## Presses above 70 N

70 N is what one finger can press with. What presses on a thing presses back on that part of the robot.

| Job | on | with | runs | hardest | longest time above 70 N |
| --- | --- | --- | --- | --- | --- |
| door open | door handle | a finger | 15 of 15 | 839 to 1027 N | 3.4 s |
| rack out | rack | a finger | 15 of 15 | 100 to 152 N | 13.5 s |
| rack out | door | lower arm (link 6) | 5 of 15 | 94 to 144 N | 0.1 s |
| food | food | a finger | 6 of 15 | 71 to 83 N | 8.7 s |
| rack in | rack | a finger | 12 of 12 | 253 to 280 N | 22.3 s |
| door shut | door handle | a finger | 12 of 12 | 110 to 124 N | 4.2 s |
| oven on | knob | a finger | 12 of 12 | 98 to 101 N | 4.0 s |

- **The fingertip on the door handle is the worst press left,** about 900 N in every run. The arm gives way in that job too, and the press stays. Why was not looked into in these runs.
- The damage check found nothing in any run.
- **The arm also gives way when nothing is touched.** In 8 of the 12 good runs it did so for 2 to 6 ticks of 10 ms while the food was in the air. Only the food touched the hand then. Most likely it takes its own speeding up and slowing down for a press. No food was lost by it.

## What the numbers do not say

- **Door, rack, shutting and knob are close to one case seen many times,** not 15 or 12 cases. Times and presses are nearly the same in every run, and so is the place to stand for the rack. Only the food really differs between the seeds.
- One kitchen, one oven, one robot, one run per seed. The robot is told by the simulation where everything is.
- Which repair did how much was not tested. The old 0 of 15 used other seeds.

## Notes on the runs

- The rule for the end was corrected after four runs, see `PLAN.md`. It could not have been met by any run.
- Seed 310 was stopped by the machine for lack of memory while it wrote its film, after its last job, and was repeated as the plan says. The first report was lost; the second run was done. Without this seed it is 11 of 14.
- The films of seeds 300 and 304 are missing for the same reason; their reports are whole.
- Films: `films/whole_job_done_seed_306.mp4` and, for the most common failure, `films/food_too_wide_seed_308.mp4`.

## Tests before the runs

The tests of the food, rack, door and chain parts and `test_pick_place_counter_to_oven.py` passed on the joined branch, but for one test: `test_a_kept_trial_is_read_back_as_it_was_tried` fails in `test_counter_to_oven_trials.py` and `test_oven_rack_trials.py`, because a generated database file is missing on this machine. It fails the same way without the food repairs. The sink test and the servo tests, with their known troubles, were not run again here.
