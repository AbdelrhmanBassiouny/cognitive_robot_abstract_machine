# Why the same kitchen does not give the same run: forecast, written before the runs

Rack job alone, seed 70, code `6287a4946`, every start in a fresh process. At most 10 physics runs.

**Read so far.** Every body gets a random id (`uuid4`) at each start. `CollisionCheck.sort_bodies` puts the two bodies of a
check in the order of those ids, and the checks are kept in a set, whose order comes from the ids too. So the collision
library is asked for (A, B) in one start and for (B, A) in another, and in another order. Its closest points can then differ
in the last digits, or be another point where two are equally near. That goes into the motion solver.
The other reader of the simulator, which looks at the clock, seems not to run in stepped physics. To be checked.

**Forecast**

1. Two starts as it is: the first thing that differs is the list of collision pairs, before any movement. The first different
   number is a collision distance or point, then the solver's input, then its output, then the servo commands, then the
   simulator. Likely 80 %.
2. With the checks in the order of the bodies' names, two starts are equal to the last digit for the whole job. Likely 60 %:
   other sets could still matter.

**Wrong if** the simulator or the solver's output differs while everything before it is equal (then: threads, clock or a warm
start), or if the runs still part with the checks in a fixed order.

| Runs | |
| --- | --- |
| 1, 2 | as it is, 1500 control cycles |
| 3, 4 | checks in a fixed order, the whole job |
| 5 to 10 | kept for what 3 and 4 leave open, and for the repair in the code |
