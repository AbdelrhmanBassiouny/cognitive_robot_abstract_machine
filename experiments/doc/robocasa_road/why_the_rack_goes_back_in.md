# Why does the rack go back in while the robot pulls it out?

# The measure

Written and pushed before the first counted run.

## What the old recordings already say

The pull is a fixed list of steps. The hand takes the bar at 34 degrees below the horizontal and pulls 6.4 cm. Then it is *told* to turn to 66 degrees without moving the bar, pulls 7.1 cm, is told to turn to 90 degrees, pulls 1.5 cm, and then the base pulls the rest. While it turns, the base is told to stand still.

- In the ten failed pulls the rack goes back during these turns, both from fully in and from half out.
- The robot stood in quite different places (up to 40 cm apart) and failed in the same way. This speaks against the **standing place** as the cause, so I do not test it.
- One new run on seed 90, not counted, compared where the robot's controller has the hand with where the physics has it. They agree within 2 mm. So the arm does follow its orders, and a slow or weak arm is not the cause.

## The possible causes

Each could be wrong. Each test changes one thing and nothing else.

| | Possible cause | Test | It is ruled out if |
| --- | --- | --- | --- |
| **T** | The **turn**: a steeper hand brings the wrist to the oven's front, which then stops the hand | *No turn*: the same steps, but the hand stays at 34 degrees | at most 1 of 5 is done |
| **B** | The **base** standing still during the turn: the arm alone cannot turn the hand and keep the bar in place | *Base free*: the same turns, but the base may move during them | at most 1 of 5 is done |
| **O** | The **tray** on the rack is in the way of the hand | *No tray*: the tray lies on the floor | at most 1 of 5 is done |
| **G** | The **grip** slips, or lets the hand turn about the bar by itself | No extra run: read from the five unchanged runs | before the wrist first touches the oven, the hand keeps within 5 degrees of a tilt it was told or is on the way to, and slides less than 2 cm against the bar |

## The runs

Seeds 60 to 64, rack fully in, door open, one run each: *as it is*, *no turn*, *base free*, *no tray*. That is 20 runs, all on one machine, three at a time, PandaOmron, layout 2, style 1, MuJoCo physics, collision avoidance on, 45 minutes of computing time at most.

**Done** means RoboCasa's check says yes *and* the plan ended without an error. Every run counts once. Only a run the machine itself stops is repeated, and that is written down.

## The rule

- I name something **the cause** only if changing it alone gives at least 4 of 5, and *as it is* gives at most 1 of 5.
- 2 or 3 of 5: it is **part of the cause**. Then the best two changes are run together on the same seeds.
- If no change gives 2 or more, no cause is shown, and I say so.
- Written down beside it: the furthest the rack went back during the pull, and the hardest press of the arm on the oven's front.

## What I expect

*As it is* 0 of 5. *No turn* 3 of 5 (1 to 5): the turn may have been put in because there is little room between oven and kitchen island, so without it the robot may run out of room. *Base free* 1 of 5. *No tray* 0 of 5. Grip ruled out.
