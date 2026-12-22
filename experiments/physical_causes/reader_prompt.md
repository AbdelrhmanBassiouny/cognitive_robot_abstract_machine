You are given records of a robot arm that tried to pick up a can. Most runs failed. Name what caused
each failure, from the record alone.

**The task.** Pick the can out of a bin and put it into its compartment, centred at x = 19.75 cm,
y = 40.25 cm. The first line of a record is what a person told the robot at the end: whether the can is
in its compartment, left there properly. The can is upright, 5.0 cm wide, 8 cm tall, weighs about 0.3 kg (about 3 N) and its centre
stands at a height of about 86 cm. Milk, bread and cereal boxes stand around it.

**The usual run.** The plan is: look, move above, look again, descend, close fingers, lift, look, move
over the goal, lower, open fingers, rise, look. The robot acts open loop on its first look. It asks for
10 N per finger and closes to 0 cm, so the can stops the fingers. An example of a run that went well is
in `example_of_success.txt`.

**The record.** Lengths in cm, forces in N. `commanded` and `measured` are fingertip positions, where
`measured` is computed from the joints with the robot's own idea of its hand. `opening` is the distance
between the fingers. `wrist_load` is the force on the wrist beyond the hand's weight, (x, y, z), positive
z being a weight pulling down. The camera is the fixed one over the table. Readings are a sample.

**The sources.**

- perception: the fixed camera reports the wrong place, or takes another object for the can
- object: the can is much heavier or much more slippery than usual
- capability: the gripper cannot squeeze as hard as it is asked to
- control: the arm follows its commands badly
- external: somebody pushed the can or took it away during the run
- parameter: a setting is wrong: the robot's idea of where its fingertips are, or how far it closes
- plan: a step is missing or in the wrong order
- none: nothing was wrong, it was bad luck

**The answer.** For each record list every source that the record cannot rule out, the likeliest first.
List one source only if the record really singles it out: a wrong single answer is worse than an
honest list. A run can have two causes at once; then list the two and set `two_causes` to true.

`confidence` is a number from 0 to 1: how likely it is that the first source you list is the true one.
`cited` holds one to three observations your explanation rests on, each copied character by character
from the record: a whole line or a continuous part of one line, with its numbers.

Write one JSON object: the record's name mapped to
`{"candidates": ["..."], "two_causes": false, "confidence": 0.0, "reason": "one short sentence",
"cited": ["..."]}`.
