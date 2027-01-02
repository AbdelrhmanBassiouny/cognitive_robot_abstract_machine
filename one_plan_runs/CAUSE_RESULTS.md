# Why the door stops: results

2 January 2027. Diagnosis only, nothing is repaired. The forecast is in `CAUSE_PLAN.md`, pushed before the runs. Each run was made once.

**Short answer.** In H and I the arm runs into the robot's own base. Not the fingers, and not the torso. The model moves the arm through the base without noticing, because nobody asks it to keep the robot away from itself. In B the grip on the flat handle is the reason. In E it is both, one after the other.

**It could have been known before.** The distance between the robot's own parts along the planned movement says no to H 141 and I 51 and yes to G's good run. The model already holds all it needs for that. So H and I are not a case for learning from tries.

## 1. Model and physics next to each other

| | H, way 141 | I, way 51 |
| --- | --- | --- |
| Hand on the handle when it closes | same within 1 mm and 0.35 degrees | same |
| Joints when it closes | another posture for the same hand: joints 5 and 7 differ by about 0.3 rad, 1 and 2 by about 0.15, base by 3 cm | nearly the same |
| Lag of the joints while pulling | normal, up to 0.1 rad, as in G | the same |
| Hand sliding on the handle before the stop | under 2 mm | under 4 mm |
| The stop | 16.66 to 16.70 s, door 0.77 rad | 17.86 to 17.98 s, door 0.77 rad |
| Right then | motors of joints 3, 4 and 6 jump to their limits | the same |
| After it | hand slides 10 mm in 0.3 s | hand slides up to 26 mm and turns up to 15 degrees |
| Arm to own body at the stop | link 6 within 2 mm of the base's support | link 5 against the foot of the arm, later link 6 on the support |
| The same movement in the model | goes on, up to 76 mm inside the base | goes on, up to 96 mm inside |

So the first thing that parts is the arm, stopped from outside by the robot's own body. The hand on the handle follows after it. In G the hand slides up to 6 mm over the whole good run.

**The torso.** It is at its bottom from the start, in the model and in physics. At the contact the arm lifts it 1 to 2 mm off its stop. The command of -0.27 comes after that: the controller keeps asking for more while nothing moves. It is a consequence, not the cause.

**The empty `at_limit`.** A gap in my recording: it was worked out only for tries that failed. The recorded movement of the model has joint 2 at -1.763 too, from door 0.5 rad on in H and 0.72 rad in I. So `RESULTS.md` is right that this limit is in the model as well, and wrong about the reason for the stop.

## 2 and 3. The hand fastened to the handle

The fastening is a weld in the physics only, active while the door is pulled.

| Run | What happened | Forecast |
| --- | --- | --- |
| H, way 141 | stops at 0.77 rad, the same place. Link 6 presses on the base's support from 0.73 rad on, up to 3000 N | same place, 85 %: right |
| I, way 51 | stops at 0.81 rad. Link 5 presses on the foot of the arm from 0.74 rad on, up to 2800 N | same place, 85 %: right |
| B, fixed way | door opens fully, no touch with the own body | opens fully, 70 %: right |
| E, fixed way | passes 0.22 rad, where the hand slipped before, and stops at 0.98 of 1.15 rad. Link 6 on the base from 0.97 rad on | past 0.22 rad, 90 %: right. Opens fully, 40 %: no |
| I, way 166, not fastened | door never opens, the hand does not get to the handle | opens fully, 60 %: wrong |

- **H and I:** a perfect grip changes nothing. The fingers are not the reason.
- **B:** another cause than in H and I. With a perfect grip the door opens, so the slip on the flat handle is the reason. The rack was not pulled out: the hand came 1.2 mm into the oven and the planner stopped.
- **E:** the slip comes first. Without it the arm meets the own body near the end.
- **I, way 166** was my own extra run. In the model it keeps 162 mm from the own body, but the model already has the hand 7 mm inside the oven while it takes the handle. In physics the hand presses there on the oven with up to 485 N and stops. So this way fails on a distance as well, another one.

The forces above are large because the motors push against a stiff fastening. They say where it presses, not how hard it would press without it.

## The robot's own body, for all ways

Smallest distance between arm and own body along the recorded movement of the model. A minus means inside.

| Kitchen | Ways | Inside the own body | Others |
| --- | --- | --- | --- |
| A | 16 | 1 (no. 132) | 5 touch at 0 mm, 10 keep 48 to 218 mm |
| D | 8 | 1 (no. 145) | 68 to 161 mm |
| G | 8 | none | 41 to 161 mm |
| H | 8 | **all**, 35 to 110 mm | |
| I | 8 | 6, 52 to 98 mm | no. 166 and no. 189, 162 mm, both with the same hold, 7 mm inside the oven |

So the ways of H are not real ways, and those of I are not either, as they stand.

The repository's fixed way in physics: G 94 mm, A 92 mm, F 11 mm, H 0.0 mm from about 0.82 rad on, I 0.2 mm from about 0.80 rad on. The fixed way's stop at 94 % in H and I is very likely the same touch. That was not tested apart. In F it is something else. C was not measured.

**Where it comes from.** `_setup_collision_rules` in `panda_omron.py` adds one rule, to avoid everything but the robot itself. Of 5152 pairs that are checked, none is within the robot. Other robots in the repository, such as the PR2, also add a rule to avoid themselves. The field `collision_avoidance` in `tasks.py` says the robot avoids itself as well. For this robot that is not so.

## 4. Could the robot have known it before?

**For H and I: yes, and without any force.** The simplest calculation is the smallest distance between parts of the robot that must not touch, along the planned movement: -76 mm for H 141, -96 mm for I 51, +94 mm for G's good run. Geometry is enough. Finger force and friction do not explain the stop, as the fastened runs show. Motor strength does not separate the runs clearly either: until 0.70 rad the busiest joint needs at most 56 % of its limit in H and 84 % in I, and up to 60 % in G's whole good run. The joint limit does not say no, as the hand still moves on in the model with joint 2 at its limit.

**What the literature does.** Holladay, Lozano-Perez and Rodriguez plan with forces along the whole movement. In 2019 they ask of a hold that it is stable, that the path can be reached, that it can take the forces, and that it is free of collisions [1]. In 2021 and 2022 they treat arm joints, hold and other contacts as one chain, and each link must bear the force of the task: a joint by its motor limit, a hold by friction, finger force and the size of the touching area [2, 3]. They take friction as known, or as a range, and prefer plans that hold over that range [3]. They calculate this before acting and do not learn it from tries. None of the three texts, as far as I read them, names the robot hitting itself as a separate check.

**For B and E, the slip: open.** That calculation for the hold is the right kind: does friction and finger force at the flat handle bear the pull and the turning? I did not do it. The forces in the fastening cannot stand in for it, because in H they are as large where the bare fingers hold well. So whether it would say no to B and E and yes to G is not known. Until it has been tried, B and E are no case for learning either. If it is tried and fails because friction or the handle's shape is not known well enough, that would be one.

**Limits.** One run each. That the check says no to bad ways is shown for two ways and G's good one. It is needed, not enough: way 166 passes it and fails on the oven.

### Read

1. Holladay, Lozano-Perez, Rodriguez, Force-and-Motion Constrained Planning for Tool Use, IROS 2019, <https://lis.csail.mit.edu/pubs/holladay-iros19.pdf>. Read: constraints and their evaluation.
2. The same, Planning for Multi-stage Forceful Manipulation, ICRA 2021, <https://arxiv.org/abs/2101.02679>.
3. The same, Robust Planning for Multi-stage Forceful Manipulation, <https://arxiv.org/abs/2208.00319>. First half read in full, the rest in summary only.

## Files

`records/physics/` holds the five runs: `.press.gz` is what presses on the kitchen, `.own.gz` what presses on the own body, and the fastening. `records/own_ways.jsonl` is the distance for every way, `records/side_*.json.gz` model and physics next to each other.
