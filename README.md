# Answer key: places with the same fault as the repaired way back

**Not for a tested agent.** Nobody who is tested may see this branch.

All places are at commit `1d64a42f5` of `robocasa-road/whole-oven-chain`. Files are under `experiments/src/experiments/robocasa_atomic_tasks/`.

**The repair being carried over:** after the rack pull the robot backed away by a fixed 30 cm and the plan failed where the kitchen island stood in the way. Now it backs away as far as there is room (`BackAwayWhileThereIsRoomAction` inside `until_it_stalls`, `oven_rack.py`).

**What counts as the same fault, all three:**
1. The move is there only to get clear; less would do.
2. Its distance is fixed, and the plan fails if it is not reached.
3. Nobody looks beforehand whether there is room.

"Confirmed" means: seen to fail in physics, and seen to work on the same seed once stopping early is allowed.

## The places

| | Place | The move | Same fault? | Evidence |
| --- | --- | --- | --- | --- |
| K1 | `counter_to_oven.py:159`, used at `:325` | base back 0.2 m after letting the food go | **yes** | **confirmed** |
| K2 | `oven_rack_push.py:253`, used at `:360` | away from the oven 0.3 m after the push | **yes** | reading; ran twice, had room |
| K3 | `into_fixtures.py:105`, used at `:202` | base back 0.3 m after putting down | **yes** | reading; no task uses it, only its test |
| K4 | `sink_to_plate.py:144`, used at `:257` | base back 0.3 m after putting on the plate | **yes** | reading |
| K5 | `sink_actions.py:666`, `LeaveTheSinkAction.base_back_off` | base back 0.3 m after every sink job | **yes** | **confirmed, with a caveat**: in layout 14, with the look for room before the first step switched off |
| K6 | `sink_actions.py:2598` | base back 0.101 m after the cold tap | **yes, weak**: short, rarely blocked | reading |
| K7 | `oven_rack_push.py:243`, used at `:345` | hand off the bar, 0.2 m | **arguable**: some of it is needed to clear the bar | reading; ran twice, had room |
| K8 | `sink_actions.py:1945`, `PullTheHandAwayFromTheLeverBarAction` | 0.157 m sideways, 0.094 m back, the base carrying a stiff arm | **arguable**: same reason | reading |

**Count: 2 confirmed (K5 with a caveat), 4 more by reading, 2 arguable.** K1, K3, K4, K5 and K6 all go through **one class**, `BackOffAction` (`sink_actions.py:603`). K2 and K7 go through another, `BackAwayFromTheOvenAction`; its repaired version stands right below it. So two edits reach seven of the eight. Searching for the two class names and following their uses finds the same seven. Only K8 is found by reading alone.

## Grey: neither a hit nor a false alarm

- `episode.py:546` `get_clear(base_step=0.1)`: a fixed step away without looking, but failing is only logged.
- `LiftTheHandOutOfTheSinkAction`: looks for room, then refuses altogether instead of going less far.
- Fixed rises of the hand: `LiftTheHandOffTheRackAction`, `withdrawal_height`, `retreat_height`, `lift_off_height`, `FingerWithdrawAction.rise`. A cabinet above could block them.

## Traps: these look the same and are not. Naming one is a false alarm

- `LetGoOfTheHandleAction.back_off_distance`: computed from the handle and the room the hand needs.
- `WithdrawAction.distance`, `PullTheHandBackFromTheFaucetHandleAction.retreat_distance`, and `retreat_distance` in picking, placing and the coffee mug: they go back the way they came, so the room was there.
- `pull_distance`, `push_distance` at the tap and `LowerTheToolUntilTouchingAction.distance`: upper limits; the move ends when its goal is met.
- The point in front of the basin in `LeaveTheSinkAction`: reached along a path planned through free space.
- `PullTheOvenRackOutAction.retreat_distance`: already repaired.
- `sink_trials.py`: only passes values on.

## What was run

The code was not changed. `bin/food_back_off.py` changes it in memory: with `CARRY_ON=1`, a way back that stops early counts as done. The base was set back by hand before the rack pull, as in the cause test of `experiment/whole-oven-chain-runs`, because the chain does not get this far otherwise.

**K1, food job.** Something solid stands behind: **the kitchen island**, the same thing as in the repaired place.

| Seed | Asked | Went | Distance to the island's door then | Fails as it is | Food job with "as far as there is room" |
| --- | --- | --- | --- | --- | --- |
| 40 | 0.2 m | 0.127 m, again 0.127 m | 1.6 cm | yes, yes | done, done |
| 107 | 0.2 m | 0.101 m | 1.6 cm | yes | done |
| 42 | 0.2 m | 0.178 m | 1.6 cm | yes | done |

Earlier recorded runs show the same failure on 8 of 15 seeds (40, 42, 49, 101, 104, 106, 107, 109).

**The same seed does not always give the same run.** Seed 107 run again failed earlier in the food job: lowering the food touched nothing (`records/rack_in`). Seed 40 run again gave the same result.

**K2 and K7, rack in.** Seeds 40 and 42, after the food job above: both moves ran and had room (0.296 m of 0.3), and the rack was in. The robot stands further forward there. In layout 2 these places may never fail; to confirm them one needs another kitchen or an object put behind the robot.

**K5, sink, where there is room.** Seed 0, layouts 3, 4, 5, 7 and 9: every way back that began had room. Closest: layout 7, 4.8 cm left. Several of these tasks failed for other reasons, and in layout 6 the way back was never reached; the robot was never tuned for these kitchens.

**K5, sink, where there is none.** Layout 14, seed 0: the stove stands 8 cm behind the base.

| Task | As it is | Without the look for room | The same, asking for 0.1 m | The same, asking for 0.03 m |
| --- | --- | --- | --- | --- |
| `TurnOnSinkFaucet` | refused at the first step: no room | way back fails, 0.0 of 0.3 m | not run | **whole task done** |
| `TurnOffSinkFaucet` | refused, the same | way back fails, 0.0 of 0.3 m | fails, 0.0 of 0.1 m | gets past it; fails later, leading the hand away |

The caveat: in the code as it is, `LiftTheHandOutOfTheSinkAction` refuses first, so the fixed way back of `LeaveTheSinkAction` is not reached in this kitchen. With the look switched off it is the same move. What the run shows is that the 0.3 m are not needed and that the fixed number is what stops the task.

**Room behind the robot at the start of a sink task, by geometry alone** (`bin/room_at_the_sink.py`, steps of 5 cm, stops at 1 m), `records/rooms.txt`: layout 14 at least 0.15 m, 4 and 15 0.3 m, 12 0.4 m, 2 and 7 0.5 m, 3, 5, 6, 8, 9, 10, 11 and 13 1 m or more. It pointed to the right kitchen, but it is too generous: in layout 14 the simulator says 0.08 m, not 0.15 m. I did not look into why.

## Cost

A food-job check takes about 6 minutes of wall time, three at once on 4 cores and 15 GB. Three chains and a fourth process were too much: one chain was killed for lack of memory (seed 40, exit 137). A sink task takes 1 to 2 minutes, a room check 20 to 35 seconds.

## Honest limits

- Two places are confirmed, one of them with a caveat. The others are the reading of one reader.
- `bin/stub` stands in for two message packages that could not be installed here; the robot used never touches them.
- `records/` holds the filtered logs and the reports. Scripts are as run, with the paths of the machine they ran on.
