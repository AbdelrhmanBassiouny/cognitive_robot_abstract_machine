# What ends the back-off at the sink, and the repair

2 January 2027. Comes after `WIDER_TESTS.md`. The forecasts are in `PLAN.md`.

**A 5 second timer ends it, not the rule. The rule is right; the end condition was wrong. One small repair, and the step works in 12 of 12 tests. Opened as #784 (the repair) and #785 (the rule, on top).**

## What ends it

The action "leave the sink" holds two steps, reach out of the sink and back off, and both are chosen only when it is their turn. The watch for "no progress" over the whole action looks for motions when it is set up, finds none, and so fires 5 seconds after the action starts. Three recorded runs each (`helpers/back_off.py`):

| | Old code | With the rule |
| --- | --- | --- |
| leave the sink starts, s of the simulation | 16.82 | 16.55 |
| reach | 2.15 s | 2.15 s |
| pause until the back-off is chosen | 1.1 s | 1.2 to 1.4 s |
| back-off needs | 1.54 s | the same, when it may finish |
| ends | 4.93 s after the start, every time | failed at exactly 5.00 s in two of three, done at 4.99 s in the third |

- At that moment the base was still moving, and the watch on the back-off itself had not fired.
- The only pair of the own body near the rule's distance: forearm against the flange and hand, 32.7 mm apart. The rule acts at 30 mm, so 2.7 mm are left, and this does not change during the back-off. Its weight is the usual one of a collision, but it does not push. The old code has no such pairs.
- No refusal of the solver, no time limit of the job. The control step is slower to compute, but the watch counts simulated time, so that plays no part.

Forecast: no progress 45 %, distance monitor 20 %, time limit 15 %, solver 10 %, something else 10 %. It is the no-progress watch, but acting as a timer, not for the reason I gave.

## The repair, and the tests again

An action whose motions are all chosen later gets no such watch. Each of its steps has its own once it is chosen.

| | Old code | Rule and repair | Forecast |
| --- | --- | --- | --- |
| hot water, 2 tests, 6 times | 7 of 12 | 12 of 12 (the repair alone: 6 of 6) | 85 %: right |
| faucet off once the hand is out | 2 of 6 | 3 of 6 | at least 5 of 6, 65 %: wrong |
| old kitchen, seed 300 | done | done | 90 %: right |
| kitchen G | 0 of 4 | 0 of 3; the rule without the repair 1 of 3 | 90 %: wrong |

- **Kitchen G** fails each time while closing the door: the forearm comes 1 mm into the door. It is the same touch in the old code. With and without the repair the same start gives the same numbers, so the repair changes nothing there. `RESULTS.md` says "G done, old and new". That was one run each, and the old one was of an earlier state of the code. G is no kitchen that works reliably.
- **Faucet off**: all three new failures and two of the four old ones are "leave the sink ran out", the other two are the judge. Not looked into.

## Wider tests again

`robocasa_atomic_tasks_test` without the stored runs, once: 168 passed, 15 failed, 1 error. Before: 165, 16, 1.

Three tests of turning the spout failed in that run and had passed before. Repeated: they fail in 1 of 6 runs with the old code and in 3 of 6 with the rule and repair. In the failing runs the hand does not start in the sink. RoboCasa puts the robot at one of two places with the same seed, 20 cm apart to the side, before any of our code runs; we then step it back 45 cm from one of them. The old code gets both places too. What makes RoboCasa choose differently with the same seed is not known. It is not Python's hash seed. In separate starts the old code got the bad place in 2 of 12, and the code with the rule in 15 of 16. I can not explain that: RoboCasa's choice is made before the rule exists.

## Does the timer still hit a motion followed by steps chosen later?

No. The watch stays on then, because it knows a motion. But its timer runs only while a motion it knows is running and short of its goal (`AnyMonitoredTaskShortOfItsGoal`). Once that motion has arrived the timer stops, and each later step has its own watch. One short test (`helpers/test_motion_then_later_steps.py`): a motion of 30 cm, then two steps of 4 s each. The watch was on, with the motion in it, and the action succeeded after 8.95 s. It was run on #784 only.

## Raw records

See `records/README.md`, which also says what was not kept: the full tick series of the back-off, the robot's place in the repeated spout tests, and the full test outputs.
