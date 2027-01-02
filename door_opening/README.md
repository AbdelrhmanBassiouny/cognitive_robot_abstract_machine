# How far must the oven door be open for the rack to come out?

From the model alone: no physics, robot still, no run counted. `helpers/door_needed.py` moves the rack with its tray along its whole way and takes the smallest distance to the door, for each opening (`door_needed.jsonl`, metres; below 0 it touches).

| | door open | 80 % | 84 % | 90 % | 92 % | 94 % | 96 % | 100 % |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F (34, 24) | rack to door, mm | -14 | -24 | -8 | -2 | 3 | 9 | 19 |
| H (29, 1) | | -4 | 3 | 21 | 26 | 31 | 37 | 47 |
| I (15, 1) | | -4 | 3 | 21 | 26 | 32 | 37 | 47 |
| G (9, 1) | | 3 | 14 | 30 | 36 | 41 | 46 | 56 |

For G also the robot, moving as in the good run of seed 406 from just before the rack moves until it is back in: it touches the door at 98 % (3 mm inside) and has 2.6 mm left at 100 %.

Limits: the door is the one with its handle cut off, which adds collision pieces (see `box_handles_runs/RESULTS.md`), and on F's door they were not looked at on their own. Every sixth sample of G's run was looked at.
