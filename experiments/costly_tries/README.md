# When a wrong try costs something, does knowing the source of a failure pay?

> **Corrected after an independent judge** (23 December 2026, on commit `4d07e2f4b2`). The judge recounted all
> numbers from the raw reports and simulated 16 counted cases again; every number held. Seven statements built
> on them went too far and are changed below: that tests save objects, what the result says about language
> models, why the gain is small, which comparison is the clearest, the word "upper limit", how firm the 4.7
> points are, and the locked drawers. See "What the judge changed".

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
solved 69 and damaged 28. That is 10.5 points more solved (95 % range 4.4 to 16.7) and 12.3 points fewer
damaged (range 6.1 to 19.3), so the study goes on. The gap is on the cup; on the drawer both solved 40 of 57.
With cheap wrong tries the gap is small: 82 against 78 solved, and the untuned *careful first* also solves
82. Everything: `python score.py check`.

*Corrected after the study.* This section first said 67 solved and 27 damaged for the *fixed order*, 12
points (6 to 19) and 11 points (4 to 18). See "A scoring mistake" below. The decision to go on is the same.

## Protocol, part 2: committed before the counted cases are drawn

**Changed since part 1, for the check or after it, always from tuning or check cases only.**

- The methods that act on a source fall back on the *order by symptom*, not on the *fixed order* (changed
  before the check).
- The test on the drawer no longer takes an open drawer for one with a push latch (before the check).
- In the check, *tests, then repair* was worse than the simple orders. It always did every test. It keeps
  this form as *all tests, then repair*. A second form, *worthwhile tests, then repair*, is tuned like its
  rivals: for each symptom and cost, the tuning cases choose how many of the most promising tests to do,
  none included, whether to try after the first find, and whether to repeat the plain try when nothing is
  found. The saved check decisions are those of the first form alone.
- The language model is told what a wrong try costs, and runs at the two ends: a wrong try is free, or only
  one is left. Between them it is not run, to save usage.

**Frozen.** `results/tuned_cup.json`, `results/tuned_drawer.json`, the prompt in `language_model_prompt.md`
and `language_model.py` (a mid-size commercial model of 2026 through its command line client, medium
effort, no tools, a new conversation for every question; its name is not written in this repository and is
available from the author), and all code as of this commit.

**Counted cases.** Seed 3001, 106 per task, 212 in all: 10 for each known source, 2 for each pair of known
sources, 8 for each untold source. Every method works on the same cases. No case is left out afterwards.

**What is counted.** For every cost of a wrong try (0, 0.5, 1, 2, 3, 4, 5, 7.5, 10 minutes):

1. solved cases, with the orders tuned for solving;
2. damaged cases, with the same orders;
3. solved minus damaged, with the orders tuned for that. The language model is the same in both.

Differences are paired by case, in points of all 212 cases, with a 95 % range from 10000 bootstrap draws of
the cases.

**What we will say.** The simple rivals are *careful first*, *fixed order* and *order by symptom*.

- *Knowing the source pays* at a cost if *source given* is better than each of the three, each range above 0.
  This is said separately for solved and for solved minus damaged.
- *Finding the source pays* at a cost if *worthwhile tests, then repair* meets the same condition. The same
  is asked of both language-model versions.
- It *starts to pay* at the smallest cost from which on this holds at every larger cost. If there is none,
  we say that it never does.
- The warning sentence helps if the warned version damages fewer cases, range below 0.
- Nothing is claimed from groups smaller than all cases; tables by task and by source are there to explain.

There are many comparisons, so a single range that just misses or just clears 0 is reported as unclear.

**Repeats of the study with other strengths.** All cups and handles at 0.6 and at 1.7 times their strength,
on the same draws, with the same tuned orders, without the language model. With another strength some first
tries do damage; those cases are left out and counted.

## Results

212 counted cases. Each cell: solved / damaged, orders tuned for solving.

| a wrong try costs | nothing | 1 min | 3 min | 5 min | 7.5 min | one try only |
|---|---|---|---|---|---|---|
| repeat | 24 / 34 | 24 / 34 | 24 / 31 | 23 / 25 | 23 / 25 | 21 / 20 |
| careful first | 153 / 32 | 153 / 32 | 139 / 32 | 102 / 11 | 102 / 11 | 102 / 9 |
| fixed order | 151 / 31 | 151 / 31 | 151 / 31 | 151 / 31 | 148 / 31 | 131 / 50 |
| order by symptom | 146 / 35 | 146 / 35 | 146 / 35 | 146 / 35 | 141 / 39 | 144 / 33 |
| all tests, then repair | 143 / 34 | 143 / 34 | 140 / 34 | 139 / 32 | 130 / 32 | 135 / 22 |
| worthwhile tests, then repair | 144 / 32 | 144 / 32 | 146 / 30 | 146 / 30 | 140 / 35 | 145 / 18 |
| language model | 136 / 28 | | | | | 135 / 22 |
| language model, warned | 133 / 22 | | | | | 128 / 21 |
| source given | 155 / 19 | 155 / 19 | 154 / 20 | 152 / 18 | 152 / 18 | 154 / 17 |

**By the rules fixed beforehand:**

- *Knowing the source* pays, in solved tasks, only when one try is left: 4.7 points more than the *order by
  symptom* (95 % range 1.4 to 8.5), 10.8 more than the *fixed order* (6.6 to 15.6), 24.5 more than *careful
  first* (17.9 to 31.1). At 7.5 minutes it does not: 1.9 points over the *fixed order* (-1.9 to 5.7). When
  wrong tries are free it is 0.9 points over *careful first* (-2.4 to 4.2).
- In solved minus damaged it never pays: with one try left it is 1.9 points over the *fixed order* tuned for
  that (-6.1 to 9.9). This result hangs on the tuning, see below. The 4.7 points are suggestive, not firm:
  *source given* is ahead in 12 cases and behind in 2 (exact p 0.013). It must beat all three rivals, which
  it does, but a correction for the 9 costs looked at gives 0.12. More than 130 ranges were looked at in the
  main study. Without the untold sources, which no test can find, the lead is 2.8 points and unclear (-0.6
  to 6.1, 180 cases; a part of the cases, so only to explain).
- *Finding the source* by tests never pays, neither in solved tasks nor in solved minus damaged. With one
  try left, *worthwhile tests* solve as many as the *order by symptom*: 0.5 points more (-1.9 to 2.8).
- *Both language models* never pay. This holds for one mid-size model at medium effort that saw no example
  of how the tests read with each source, while the tuned methods had learnt from 102 cases per task. It
  says nothing about language models that get the same. With one try left the plain one solves 4.2 points
  fewer than the *order by symptom* (range 9.0 fewer to 0.5 more), the warned one 7.5 fewer (2.8 to 12.3
  fewer).
- *The warning sentence*: no clear effect. Damage falls by 2.8 points when tries are free (range -6.1 to
  0.5) and by 0.5 with one try left (-3.3 to 2.4). Solved cases fall by 1.4 (-4.2 to 1.4) and 3.3 (-6.6 to
  0.0).

**Damage alone** was counted but was not one of the two conditions for "pays".

- *Source given* damages fewer cases than all three simple rivals while a wrong try costs up to 3 minutes:
  19 against 31 to 35 when it is free, at least 5.7 points fewer (1.9 to 9.9). From 5 minutes on *careful
  first* damages the fewest, because it stops early, and solves a third fewer.
- With one try left, *worthwhile tests* damage 7.1 points fewer than the *order by symptom* (3.8 to 10.8)
  with as many solved: 18 cases against 33. With cheaper tries the two are 2.4 points apart or less. This is a
  secondary count with no rule set beforehand, against one rival that was tuned for solving only. It does not
  show that tests save objects: rivals without tests damage as few when they are tuned for it or careful, at
  the price of solved tasks. *Careful first* damages 9 (102 solved); the *order by symptom* tuned with damage
  as costly as a solved task damages 8 (114 solved), *worthwhile tests* tuned the same way 7 (121 solved); one
  try by symptom with damage worth half a task, tuned afterwards on the tuning cases, damages 14
  (139 solved).

**Weaker and stronger objects.** Solved / damaged with one try left.

| strength | cases | *source given* beats all three in solved tasks | source given | order by symptom | worthwhile tests |
|---|---|---|---|---|---|
| 0.6 | 155 | at 0 to 3 and from 7.5 minutes; at 4 and 5 the range touches 0 | 94 / 30 | 82 / 50 | 83 / 41 |
| 1 | 212 | with one try only | 154 / 17 | 144 / 33 | 145 / 18 |
| 1.7 | 212 | with one try only | 164 / 7 | 155 / 12 | 149 / 11 |

So by our rule it starts to pay at 7.5 minutes with weak objects and at one try otherwise; with weak objects
it is ahead nearly everywhere (5.2 to 7.7 points over the best rival). In solved minus damaged it is ahead
with weak objects at 0 to 3, 5 and 7.5 minutes but not with one try left, so by the rule it does not start
to pay. Finding the source by tests pays at no strength; with strong objects and one try left it solves 2.8
points *fewer* than the *order by symptom* (0.9 to 5.2 fewer).

**Looked at afterwards: the tuning for solved minus damaged.** Tuning for this made several methods worse at
it on the counted cases, *source given* too (136 / 14 instead of 154 / 17 with one try left): it learnt to
give up too early. If every method gets whichever of its two tunings did better, *source given* leads the
best simple rival at every cost, by 5.7 to 9.0 points, and the range is above 0 up to 2 minutes and from 7.5
minutes. With one try left it is 9.0 points (1.4 to 16.0). The better tuning was picked by looking at the
counted results. Picking it on one half of the cases and counting on the other gives 9.0 points (1.9 to
16.1) over the *fixed order*, so the picking did not make the lead. Still, this was not planned: it is a
hint to test on new cases, and the "never" above is not firm. `python better_tuning.py counted`.

**Why the gain is small.**

- On the drawer, one try with all repairs at once does as well as any single choice can: it solves 71 cases,
  and no more than 71 can be solved by any set of repairs. So there the source cannot matter for solving.
  On the cup this is not so: all repairs at once solve 60 and damage 40, while 90 can be solved. Most of the
  harm comes from force, the harder grip and the harder pull: sets of repairs with one of them damage 43 cups
  and 9 drawers on average, sets without 11 and 1. The others cost only some seconds and seldom get in each
  other's way. The small gain is therefore largely a property of this set-up, not of robots.
- How the first try ended already says much: a cup that slid out, or a drawer that did not move.
- Half of the lead of *source given* with one try left (5 of 10 cases over the *order by symptom*) comes from
  sources nobody had told the robot of, which its tests cannot find.
- Where a wrong repair does harm, the source counts: with one try left, 7 of 10 locked drawers lost their
  handle under both tuned orders and none with tests, the source or the warned language model. *Careful
  first* lost none either, without any source or test.
- With one try left, *all tests* named the true sources exactly in 81 of 212 cases, the language model in 90.
  *All tests* did 3.0 tests per case, 1.4 minutes of robot time in all with the try, and the tests damaged
  nothing. With weak objects they damaged 7 of 155. They cost less than expected; what they found was too
  often incomplete.
- The language model opened 1 of the 10 drawers that only ran hard, the tuned orders 9. It pushed first and
  did not pull harder, as its test reading could mean a lock as well. It had seen no example of how the tests
  read with each source; the tuned methods had learnt from 102 cases per task. That is a handicap we gave it.

**One case where the source helped** (`c100505`, one try left): the fixed camera was shifted, the cup was
weak. Both tuned orders used all repairs, the harder grip among them, and crushed the cup. Four short tests
showed that the cameras disagree by 28 mm; looking closer alone solved it. *Careful first*, which leaves the
harder grip out of its first try, solved it too.

**One where it did not** (`caa83e7`, one try left): a stool stood before the drawer, which nobody had told
the robot of. The tuned orders pulled harder anyway and pushed it aside. They solved all 8 such cases without
knowing the source. *Careful first* solved none of them with one try.

**Limits.**

- Simulation only, two tasks, one arm. The size of the lead depends on how we mixed the sources: without
  hard-to-repair ones such as the lock there would be less damage to avoid.
- Strengths of the objects and the costs are our choice; only their range is tied to figures.
- The orders were tuned on 102 cases per task and may be a little too fitted, above all those tuned for solved
  minus damaged.
- Cases that the first try damaged are left out: no method can help there. They are counted in the data.
- There are many comparisons, and the one the result hangs on (4.7 points, the weakest of the three at one
  try) is 10 cases of 212.
- *Source given* is not a true upper limit, though the protocol calls it so. With one try, some set of repairs
  solves 161 cases; *source given* solves 154. It repairs as tuned for the source, not as best for the case.
- 21 cup cases share seed, sources and drawn strengths with a drawer case, so the 212 are not quite
  independent. Keeping such pairs together moves the main ranges by 0.4 points or less.
- A robot that drives was not tried.

**A scoring mistake, found and corrected.** Some cup and drawer cases have the same identifier (21 of 106
in the counted set, 6 of 57 in the check). `score.py` looked decisions up by identifier alone and so scored
those cup cases with what the methods had done on the drawer. A second count from the raw files (`recount.py`,
which shares no code with it) showed it. The simulation, the tuning and what the methods did were not
touched. All numbers here are the corrected ones; both programs now agree in every cell.

**After the protocol was frozen** only this changed: the correction above; the language model's answers are
saved after each part and a failed call of its client is repeated; the score is printed with one decimal and
by kind of case; `recount.py`, `better_tuning.py` and `judge_checks.py` were added.

**What the judge changed.** It had not built this; its report is in `judge_report.md`. Its own programs are
not here, but `judge_checks.py` computes its new numbers again with ours. Changed: the seven statements
named at the top; the missing verdict on *finding the source* in solved minus damaged; that the better
tuning was picked on the counted results; the shared draws of 21 pairs. The judge also found: no way for a
method to see the true source; tuning, check and counted cases drawn apart; a stronger rival of its own
(nearest neighbours on the first try's readings) no better than the *order by symptom* (141 / 30 against 144
/ 33). It could not check that the protocol was public before the draw; GitHub's push log shows the freeze
at 11:23:00 UTC and the counted cases at 11:36:35 UTC on 23 December 2026. It did not ask the language model
again or repeat the tuning.

## Design note for the next experiment (nothing run yet)

1. *Tasks where the right repair for one source harms another.* Checked before anything is counted with the
   judge's test: every set of repairs as the only try on every tuning case. All repairs at once must solve
   clearly less than the best single try of each case. Here the drawer fails this test (71 against 71) and the
   cup passes it (60 against 90).
2. *What a broken object counts* is fixed first, as one number in solved tasks, and is the main measure. Tuning
   and counting use the same number.
3. *The simple rivals are tuned with that number too*, the *order by symptom* above all, so that a method
   cannot look careful only because its rival was not asked to be.
4. *The language model gets the same example cases* the tuned methods learn from, with their test readings and
   what each repair led to.
5. *One main comparison* at one cost, named beforehand, with enough new cases to see a lead of 5 points; the
   untold sources counted apart. All other comparisons only explain. No cup and drawer cases with a shared seed.

## Recomputing it

Python 3.13 with `mujoco` 4.2.0 and `numpy` 2.5.5 (`pytest` for the tests). All results are in `results/`:

- `tuned_*.json`: what tuning chose; `tuning_*.json.gz`: the cases it used, with every report;
- `check_*`, `counted_*`: the cases with every report, and what each method did (`*_decisions.json`);
- `counted_*_language_model.json`, `*_transcript.json.gz`: what the language model did, asked and answered;
- `score_*.txt`, `better_tuning*.txt`, `judge_checks.txt`: the printed tables.

`every_try_*.json` holds how each counted case ends with each set of repairs as its only try; `python
judge_checks.py` prints what is drawn from it, with `simulate` it is simulated anew.

`python score.py counted` rebuilds all tables from these files in under a minute; `counted 0.6` and `counted
1.7` the repeats, `check` the check. `python recount.py counted` (or `check`, `counted_strength0.6`,
`counted_strength1.7`) counts solved and damaged cases again, with nothing but Python. To simulate anew:
`python tune.py cup`, `python study.py counted cup`, the same for `drawer`; `python -m pytest --noconftest
test_success.py` checks the judge of success.
