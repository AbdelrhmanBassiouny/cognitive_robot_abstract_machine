# The robot avoids itself: plan and forecast

Written and pushed before any run with the new rule. Before it only the old code was run, to find jobs that it does complete.

**The change.** Branch `robocasa-road/the-robot-avoids-itself`. The planner keeps the Panda's own parts 3 cm from each other, as it does for most robots here, and stops a movement in which they touch. Parts on the two sides of one joint may touch, because RoboCasa's own physics never checks them either, and so may the fingers.

**Old and new.** Old is this branch: `experiment/one-plan-for-door-and-rack` with #779, #781 and #783. New is old and the change.

## 1. Not worse

| Jobs | Runs | Forecast |
| --- | --- | --- |
| Old kitchen, whole oven job, seeds 300, 302, 303 | new; old is known: all done | all three done: 75 % |
| Kitchen G, seed 406, whole oven job | new; old is known | same jobs done as before: 75 % |
| Other RoboCasa tasks in physics, seed 0, that the old code completes, at least 6 | old and new | none done before fails twice: 70 % |

A job that was done and fails is run a second time. If it fails twice, I stop and report, without tuning.

## 2. Better

The repository's fixed way, once each.

| Kitchen | Old | Forecast for the door fully open |
| --- | --- | --- |
| H, seed 407 | stops at 94 % | 35 % |
| I, seed 408 | stops at 94 % | 35 % |
| E, seed 404 | hand slips at 0.22 rad | 10 %, the slip comes first |

## 3. The trial in the model again

Same ways, same limits as before, door fully open. A way now counts only if the robot keeps off itself.

| Kitchen | Forecast: at least one way |
| --- | --- |
| H | 45 % |
| I | 60 % |
| C | 15 % |
| F | 10 % |

If H or I has one, the one with the most room is run once with physics. Forecast: door opens fully, 50 %. `at_limit` is now recorded for ways found too.

Time for one control step: 5 to 25 % longer.

# Second forecast, with one pair left out

Written and pushed before any run with it.

**What changed.** The first form of the rule asked 3 cm between all own parts that physics can press together. Link 5 (forearm) and link 7 (flange) are never more than 22 mm apart once joint 6 is above about 1.2 rad, where the arm works. So the robot found no place to stand and all nine tasks refused, see `RESULTS.md`. Now this one pair is not checked. Link 5 and the hand still are.

**The reason is geometry, not our runs.** Two other robots here with this arm (`franka_mobile_fr3_duo`, GARMI) leave the pair out too.

**What it may cost.** With joint 6 below about 0.7 rad the two can touch and the planner does not see it. So every run prints, at each physics step, the smallest joint 6 and any press between the two (`helpers/five_seven.py`, line `FIVE_SEVEN`).

| Question | Forecast |
| --- | --- |
| The nine tasks that were done before: none fails twice | 70 % |
| Old kitchen, whole job, 300, 302, 303: all done | 75 % |
| G 406: the same jobs done | 75 % |
| H and I, fixed way, door fully open | 30 % each |
| E, fixed way, door fully open | 10 % |
| A way in the model: H, I, C, F | 45 %, 60 %, 15 %, 10 % |
| If H or I has a way: it opens the door in physics | 50 % |
| Joint 6 below 0.7 rad in any run | 25 % |
| A press between link 5 and link 7 in any run | 5 % |
| One control step is longer by | 5 to 25 % |

Stop rule: a job that was done and now fails twice stops the work. If another pair can never keep 3 cm, I report it with its largest possible distance and do not leave it out myself.

## What the next step needs

- Scripts: `helpers/`, the others in `one_plan_runs/helpers/`. Kitchens as layout, style, seed: A 7 1 400, B 4 13 401, C 42 54 402, D 12 1 403, E 31 10 404, F 34 24 405, G 9 1 406, H 29 1 407, I 15 1 408, J 35 20 409.
- After this, without physics: does the hold bear the pull in B, E and G (friction, finger force, limit surface), from the records in `one_plan_runs/records/physics/` and the earlier records of the fixed way. Its forecast is written before it is worked out.
- State on 2027-01-02, 13:45 UTC: all nine other tasks done with the second form (commit `08eb18b524` of the pull request branch), no joint 6 below 1.05 rad, no press of link 5 on link 7. Whole jobs (300, 302, 303, G, H, I, E) running, then the trial in the model (`helpers/ways_itself.sh`), then the time of one control step (`helpers/tick_time.py`, alone on the machine), then the draft pull request on `robocasa-road/base`.
- State, 16:00 UTC, before the next four runs. Whole jobs 300, 302, 303 and G all done as before. H and I stop at 0.984 of 1.05 rad, as before. E reaches 0.985 of 1.15 rad, but the *old* code reaches 0.978 twice too: the slip at 0.22 rad came from a run with an earlier state of the code. So E no longer slips, and that is not thanks to this change. The model finds no way for H, F and C, and 7 for I.
- Four extra runs and their forecast. I, way 166 (most room to the own body, 162 mm, but it failed at the handle before): door opens fully, 15 %. I, way 308 (most room of the others, 31 mm): door opens fully, 50 %. B, fixed way, old and new once each, only to know whether its slip is still there with this state of the code: slips in both, 60 %.
- Part (a) is finished: `RESULTS.md`. Next: part (b), the hold calculation without physics runs, forecast first. Note for it: with this state of the code E no longer slips (0.98 rad, old and new), B stops at 0.435 rad. Records: `records/whole/old/seed_401` (B), `seed_404` (E), `records/whole/new/seed_406` (G).

# Part (b): does the hold bear the pull? Forecast

Written before the calculation. I have seen the recorded finger forces of B, E and G, but not the friction values, the shape of the handles or what the doors need.

**The cases changed.** With this state of the code E holds: in both codes it gets to 0.98 rad without slipping. So a right calculation says no to B and yes to E and G. E with the earlier code (slip at 0.22 rad) is a second thing to look at, if the cause is in what differs.

**The calculation.** As in the papers on forceful manipulation (Holladay, Lozano-Perez, Rodriguez 2019, 2021): each finger pad presses with the finger force and bears a force along the pad and a turning about its normal, inside an ellipsoid (limit surface) given by the friction and the size of the touching patch. The load on it is worked out twice:

1. *Before the pull*, from the door alone: weight, friction and damping of its joint, over the lever arm.
2. *After the pull*, from the record: the force between fingers and handle that was really there.

Only the first could say no to a way before it is tried.

| Question | Forecast |
| --- | --- |
| 1 says no to B | 25 % |
| 1 says yes to E and to G | 80 % |
| 1 is right for all three | 20 % |
| 2 shows B over the limit just before the slip | 70 % |
| 2 shows E and G inside it | 60 % |
| The pull in the record is more than twice what the door needs, in B | 75 % |

If 1 fails and 2 is right, the load comes from the way the robot pulls and not from the door. Then the missing piece is a model of that load.

# Is B's door stuck in RoboCasa's own program too? Forecast

Written before the check. I know that the touching shapes in our model have RoboCasa's numbers, but I have not looked at RoboCasa's own compiled model.

**The check** (`helpers/own_door.py`). Once RoboCasa's program alone, with its own compiled model and solver settings and none of our modules loaded, once the same kitchen as our code compiles it. No robot touches anything. First the door is put at every angle and the contacts are listed. Then a slowly growing torque on its joint opens it, with the door's weight carried, so that what is left is what resists. *Stuck* means: it takes more than 60 N m (about 140 N at the handle) somewhere on the way. Each model is also run with the solver settings of the other, to tell the model from the settings. First on B, J and F, then on all 21 ovens if the way is the same.

| Question | Forecast |
| --- | --- |
| B is stuck in RoboCasa's own program | 80 % |
| If not, it is a solver setting of ours and not the shapes | 60 % |
| J opens with little torque in both | 75 % |
| F opens with little torque in both | 70 % |
| Ovens of the 21 that touch while opening, in RoboCasa's own | 3, between 2 and 6 |
| Ovens of the 21 that are stuck, in RoboCasa's own | 1, between 1 and 3 |

## What ends the back-off after the hot water (forecast, before looking)

Seen so far: the lever is hot, the hand comes out, the base's back-off is ended early, the nearest checked pair is at 34 mm.

- 45 %: the "no progress" rule fires, because the arm is pushed away from itself or from the sink while the base should move.
- 20 %: a violated distance or collision monitor ends it.
- 15 %: the time limit of the step or job.
- 10 %: the solver refuses.
- 10 %: something else.
- The rule is right to refuse (the way really comes too near the own body): 20 %.
- One small change follows from the cause: 50 %.

Found: none of the first four. The watch on "leave the sink" is a plain 5 s timer, because that action holds only steps that are chosen later. The old code needs 4.93 s, the new one 4.99 s or more.

Repair, and its forecast (written before the runs): an action whose motions are all chosen later gets no such watch; each of its steps has its own.

- 12 of 12 hot-water tests with rule and repair: 85 %.
- "Faucet off once the hand is out", 6 times: at least 5 with rule and repair 65 %; the base stays below 5: 60 %.
- Kitchen G and the old kitchen done: 90 % each.

# A slow pull on B's door: forecast

The door's asked speed goes from the present one to 0.2 rad/s, by a change in the run helper only. Code and way as in B's last run, with the repair above.

| Question | Forecast |
| --- | --- |
| B opens fully at least once in two runs | 55 % |
| B opens fully both times | 45 % |
| most force at the handle in B, while it rubs | 180 N, between 140 and 230 |
| the hand stays within 10 mm of its place on the handle up to 0.57 rad | 60 % |
| after the door is open, the way still fails later (the robot's own base, as in H and E) | 35 % |
| G still opens | 92 % |

What may go wrong: the commanded door runs ahead of the real one, so that the pull still grows to what the fingers bear.
