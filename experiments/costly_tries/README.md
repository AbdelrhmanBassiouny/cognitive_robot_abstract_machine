# When a wrong try costs something, does knowing the source of a failure pay?

## Protocol, part 1: committed before any tuning and before the upper-limit check

**Question.** A robot's first try failed. Does it solve more tasks, or break less, if it first finds out
where the failure came from, compared with strong simple rivals that do not?

**Robot and physics.** A UR10e arm (Tracy's arm; MuJoCo Menagerie's kinematics, masses and joint servos)
with a parallel gripper, in plain MuJoCo with friction contact. The arm computes its joint goals from a
model of its own, in which its stand does not move and its hand sits where it was built. Nothing of this
repository's stack is used.

**Tasks.**

- *Cup*: take a cup with a drink from the worktop to one of two places on a tray. The cup can be crushed,
  tip over, spill, or fall off the worktop. Any of these ends the case.
- *Drawer*: open a drawer at its handle by at least 20 cm. The handle can come off, which ends the case.

**Success** is read from the raw state only: the cup stands within 3 degrees of upright, on the tray's own
surface, within 3 cm of a place, at rest, not touched by the robot and never damaged; the drawer is open by
20 cm, at rest, not touched, its handle never overloaded. `test_success.py` checks this on states built by
hand, a lying, a leaning and a dropped cup among them.

**What can be wrong** (`cases.py`). The robot's settings and plan are always right, so nothing can be read
off them. Strengths and directions are drawn at random.

| | the robot knows it can happen | nobody told the robot |
|---|---|---|
| Cup | fixed camera shifted 12-35 mm; hand bent 9-20 mm; slippery cup (friction 0.2-0.07); wobbling stand (1.5-0.8 Hz); flat thing on the place (6-14 mm); one bump during the first try | a reflection shifts both cameras' view by 12-25 mm; the cup weighs 0.9-1.5 kg |
| Drawer | fixed camera shifted 16-45 mm; hand bent 14-30 mm; greasy handle (0.14-0.07); push latch; runs hard (35-85 N); locked | a stool in the way; a spring closes it again |

Two known sources at once also occur, in every pair.

**A case** starts after a first plain try that failed without damage. Draws that succeed or do damage at once
are left out and counted, as no method can differ there.

**What the robot can do next.** A *try* with any set of five repairs (`actions.py`), a *test*, or *stop and
call a person*. Tests take robot time, and they really touch the cup or the handle, so they can do damage.
Tests, their thresholds and the repairs do not fit the untold sources.

**What a wrong try costs.** There is no published figure that fits both tasks: a patent on picking robots
lets a robot wait 1 to 5 minutes for a person (US 10793357), and nothing usable was found for replacing what
broke. So the cost is varied. Each case has 10 minutes of robot time and at most 6 tries. Each wrong try
costs an extra 0 to 10 minutes on top of the time it takes: at 0 all 6 tries can be used, at 10 only one is
left. Tests and slow motions use up the same 10 minutes. Physical damage comes on top and ends the case.
How weak cups and handles are is also our choice (crushed at 14-60 N, spread evenly in the logarithm; the
handle comes off at 60-222 N, where 222 N is what laboratory drawer pulls are tested with by SEFA). The study is
therefore repeated with all of them stronger and weaker.

**Methods.** The same sensors, repairs, tests and budget for all. Two methods that do the same get the same
result, down to the noise.

1. *Repeat*.
2. *Careful first*: all harmless repairs at once, twice, then also with force, then stop. Not tuned.
3. *Fixed order*: one order of repair sets for all cases of a task, the best found on the tuning cases, for
   each cost separately.
4. *Order by symptom*: the same, but one order for each way a try can end (touched something, closed on
   nothing, lost the grip, did not move, ...). It needs no source. Added because it is the strongest simple
   rival we could think of.
5. *Tests, then repair*: tests in the order most promising for the symptom; the repairs tuned for the source
   found; if nothing is found or the repair fails, further tests, then the fixed order.
6. *Language model*: sees the same reports, may ask for the same tests and any set of repairs. A second
   version gets one more sentence: a wrong try can break the object for good, so be sure before acting.
7. *Source given*: every true source for free, and the repairs tuned for it, the untold ones included. The
   upper limit.

**Separate cases.** Tuning (seeds 1001, 1002), upper-limit check (2001), counted (3001).

**Upper-limit check and stop rule.** 57 cases per task: 6 for each known source, 1 for each pair, 3 for each
untold source. The study goes on only if, with one try left, *source given* solves at least 5 points more
than the *fixed order* with a 95 % range above 0, or does damage in at least 5 points fewer cases with a
range above 0 while solving no fewer. Otherwise finding the source cannot help here, and we stop.

## Upper-limit check: passed

114 fresh cases (57 per task). With one try left, *source given* solved 81 and damaged 14; *fixed order*
solved 67 and damaged 27. That is 12 points more solved (95 % range 6 to 19) and 11 points fewer damaged
(range 4 to 18), so the study goes on. The gap is on the cup; on the drawer both solved 40 of 57. With cheap
wrong tries the gap is small: 82 against 76 solved, and the untuned *careful first* also solves 82.
Everything: `python score.py check`.
