# The plan, written before the counted runs

## Question

Does an arm that feels its press and gives way keep the robot from pressing hard on the
kitchen while it pulls the oven rack out, and does it still do the job?

## The four ways compared

| Name | What it is |
| --- | --- |
| `as_it_is` | today's pull, unchanged |
| `relax_once` | the simple rival, no sense of force: just before the hand lets go, every arm joint is told to stay where it is, so the push stored in the set points is forgotten |
| `arm_gives_way` | the committed `ArmGivingWay`: before every tick, the press of the hand is worked out from the joint torques, and all arm joints are eased off together when it is above 70 N |
| `relax_once+arm_gives_way` | both |

70 N is what one of the robot's own fingers can press with for long. It is read from the
robot, not from the oven. The same code and the same number are used everywhere.

Seeds 120 to 129, ten for each way, all new. Job: `rack out`. Every run that starts counts,
also one that raises or runs out of time (45 minutes). Nothing is changed after the first counted
run has started.

## What is measured

From the simulator's contacts, which the robot never reads. A press is the mean over 20 ms.

1. Hardest press of one robot body on the door, the rack, the tray and everything else.
2. How long all presses on a thing together are above 70 N. For the rack this includes the grip
   itself, so there the hardest press counts more.
3. Hardest press on the door while letting go, and by the arm's links during the pull, apart.
4. Rack out by RoboCasa's own check; job done without an error; anything fallen or moved.

## What is expected

Said after 30 runs on the old seeds 60, 61, 62, 70, 75 and 76, which looked for the cause and are not counted
(`records/cause`).

- `as_it_is`: above 100 N on the door in at least 5 of 10 runs; some of them for over 10 s.
- `relax_once`: a press of the palm above 70 N while letting go in at most 3 of 10 runs, but where
  it happens it lasts long, because the push builds up anew. It cannot help against an arm link
  hitting the door during the pull.
- `arm_gives_way`: above 100 N on the door in at most 2 of 10 runs, and never for over 1 s. Short knocks
  stay possible, because the arm is looked at only every 20 ms and the base does not give way: in
  the runs on old seeds the base drove back towards the oven just before each knock.
- `relax_once+arm_gives_way`: no better than `arm_gives_way` by more than 1 run of 10.
- The rack is out in at least 9 of 10 runs of every way.

## What would prove the idea wrong

- `arm_gives_way` still presses above 100 N on the door for over 1 s in 3 or more runs, or
- it loses the rack or ends with an error in 2 or more runs more than `as_it_is`, or
- `relax_once` alone does as well on every count, here and in the other jobs: then sensing force
  is not worth its cost for these jobs.

## The check that it is not made for this job

The same code and number, seeds 120 to 124, `as_it_is` against `arm_gives_way`: `door open` and
`rack in`, each alone. `relax_once` is part of letting go of the rack bar only, so it does
nothing there.
