# Why the same kitchen did not give the same run: what came out

Code `6287a4946`, every start in a fresh process, every number of every control cycle in full precision. 8 of 10 physics runs used.

**Cause.** In our code: the order of the collision pairs, and which of the two bodies of a pair comes first. Both follow the
bodies' ids, which are drawn at random at every start. Repaired in #779.

**Where two starts part** (rack job, seed 70, as it is)

| Cycle | First difference | How large |
| --- | --- | --- |
| 0 | collision pairs: the same 56, in another order, and with the two bodies of a pair exchanged | distance of a pair: 7e-17 |
| 524 | input of the motion solver | |
| 526 | output of the motion solver | 1e-12 |
| 526 | servo commands | 7e-18 |
| 527 | simulator: speeds | 3e-18 |
| 532 | simulator: positions | 1e-20 |

Simulator, contacts and solver never differ while everything before them is equal. So it is no thread, no clock and no warm start.

**With the pairs in a fixed order**

| Runs | Cycles | |
| --- | --- | --- |
| rack job, seed 70, order changed in memory | 5807 | equal to the last digit |
| rack job, seed 70, repair of #779 in the code | 5807 | equal to the last digit, and equal to the two above |
| door job, seed 40, repair of #779 | 1815 | equal to the last digit |

In the door job RoboCasa's counter tops were put in a fixed order too. That kitchen has one usable top, so it should not matter.

**Forecasts:** both right.

**Still different between two starts:** the names of the solver's rows for self contact, (A, B) or (B, A). They follow the ids
too. No number differed, but the arm was never seen close to itself here. An existing test expects that order, so it was left.

**Not shown:** the whole chain, other seeds, another machine. The door job was not run again without the repair: that its
two runs parted before is from the arm session's records.

**What this does not mean.** Being able to repeat a run exactly is for finding faults and for evidence. That 0.1 mm decides
between done and lost is a weakness of the robot's plans. A repeatable simulation hides it: seed 70 now always gives "done",
which says nothing about how safely. Counts stay with several runs under small differences.

`records/`: a hash of every list of numbers per cycle for each run, and the comparisons in full. The full numbers (90 MB) are not kept.
