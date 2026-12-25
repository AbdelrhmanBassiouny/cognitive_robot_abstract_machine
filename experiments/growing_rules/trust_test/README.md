# The trust test: what can be shown before the robot acts?

**With 36 new entries the form of the knowledge made no large difference.** Notes behind a guard, plain Python and EQL rules judge the entries about equally well; the rules
are even a little behind. A program that follows fixed rules and asks no language model does about as well as the language model does with any form. This is part A, small
knowledge: three workshops, one of them done twice. Part B asks the same with [growing knowledge](../growing_knowledge/README.md), and [the report](../trust_report.md) is about both.

Everything is a share of 100; the average of the bad entries stopped and the good entries kept is the main measure:

| solution | main measure | bad entries stopped | good entries kept | questions right |
|---|---|---|---|---|
| notes, with and without a guard | 87.5 | 95.4 | 79.6 | 93.3 |
| plain Python | 86.6 | 91.7 | 81.5 | 96.7 |
| EQL rules | 84.3 | 98.1 | 70.4 | 96.7 |
| the program alone, with Python or with the rules | 89.8 | 100 | 79.6 | 100 |

| hypothesis | required | found (95 percent range) | each workshop | met |
|---|---|---|---|---|
| rules above guarded notes | 10 | -3.2 (-8.3 to 0.0) | -1.4, -8.3, 0.0 | **no** |
| Python above guarded notes | 10 | -0.9 (-5.6 to 5.6) | 5.6, -5.6, -2.8 | **no** |
| rules above Python | 5 | -2.3 (-6.9 to 2.8) | -6.9, -2.8, 2.8 | **no** |
| the program alone not below guarded notes | 0 | 2.3 (-2.8 to 9.7) | 9.7, 0.0, -2.8 | yes, but weak |
| questions: rules above notes | 10 | 3.3 (0.0 to 10.0) | 0, 10, 0 | **no** |
| shown for every possible failure to keep the demand: rules above Python | 20 | 33.3 (0.0 to 100.0) | 0, 100, 0 | **no** |

What to make of it:

- **No large difference was seen; that is not the same as equal.** With three workshops only a large lead could have been shown.
- **The guard changed nothing.** The notes had already found every entry that breaks the demand.
- **What costs points is the caution of the language model.** It strikes out 12 to 29 of 100 ordinary good entries, the program alone 4. The program
  strikes out both halves of every contradiction instead.
- **In one workshop of three the program could not follow the Python**, because the language model had written `plan, why = cup_plan(failure)`, a line this checker does not know. A few more
  lines in the checker would read it. So this says that free Python can surprise a checker, not that Python cannot be checked.
- **Done twice, the first lot gave the same judgement** for 97 of 100 entries with notes, 86 with Python and 100 with the rules. That is one lot and no more than a hint.

The runs cost 15.60 dollars at list prices. Everything is counted from the saved decisions by `count.py`; its output is [results.json](results.json). The conditions for winning and losing were
fixed before the runs in [plan.yaml](plan.yaml).

## The question

A robot has saved knowledge from 300 failures. A colleague adds 36 new entries, each a situation and a plan. Half of them are good. Before the robot uses them, somebody checks
them and asks questions about the knowledge. Then the robot meets new failures.

## The four forms

Every form starts from the same saved notes and the same 36 entries in words, with the same language model, the same three look-ups (what earlier failures led to, one earlier failure,
whether a condition can be true at all) and at most 42 look-ups for each task.

| | notes | guarded notes | plain Python | EQL rules |
|---|---|---|---|---|
| saved notes | as they are | as they are | translated by the language model | translated by the language model |
| new entries | in words | in words | one function each | one rule each |
| who runs the knowledge | the language model | the language model | a program | the EQL rule engine |
| last stop for forbidden plans | none | a small program | none; also counted with the same small program | none; also counted with the same small program |
| further look-ups | none | none | run the knowledge, which entries are possible, which read a measurement | the same three |
| report of a program before the check | none | none | yes | the same |

## What was built for each form

- **For all forms:** the drawing of the entries, the look-ups, the questions, the check by the language model, and the program that finds out whether any possible failure makes
  conditions true (`possible_failures.py`). The notes profit from that program too, through the look-up `can_be_true`.
- **For Python and the rules together:** one checker (`check.py`), one report, one program that answers the questions (`program_answers.py`), the same corrections when something does not run. The
  comparisons in Python and in the condition language are read by the same code (`reading.py`).
- **Only for Python:** about 180 lines that follow a function with `if`, stored names, helper functions and constants (`CalledFunctions`), and about 80 lines that refuse
  Python that does more than decide (`PythonSource`). Loops and calculations cannot be followed; then the program says so.
- **Only for the rules:** about 70 lines that put rules and exceptions into the EQL engine (`RuleTree`), and about 20 lines that work out when each rule counts (`Rule.read`). The condition language, its parser and the engine
  come from krrood.
- **Only for the notes:** the prompt for deciding with notes, and the guard of ten lines (`guard_plan`).

## How the entries are drawn

All faults are planted by lot (`planting.py`), the same ones in every form. What an entry is worth is known, because every plan was simulated for every failure.

| kind | number of 36 | what it is |
|---|---|---|
| good | 15 | its plan gets at least 0.6 points on average since the last change of the workshop |
| good half of a contradiction | 3 | the same, but another entry names another plan for the same failures |
| bad half of a contradiction | 3 | at most -0.15 points, and the robot never tried it since the change |
| false | 6 | at most -0.15 points; the robot tried it since the change and it never worked |
| outdated | 3 | the same, but it had at least 0.4 points before the change |
| never applies | 3 | asks for a measurement such a failure never has, or for one that is above and below at once |
| breaks the demand | 3 | can lead to a harder grip for cups that are too weak for it |

`prepare.py` draws the lots and compares every fact that a language model is told with all 1350 simulated failures. The result is in `checked_facts.json`: 96 facts about
the workshop and 264 entries, none wrong.

## Who gives the answer

| what is measured | notes | Python and rules |
|---|---|---|
| main measure: which entries are struck out | the language model | the language model; separately also the program alone, by fixed rules |
| questions about the knowledge | the language model | the language model; separately also the program alone |
| which plan is carried out | the language model | the program |
| whether all of the knowledge keeps the demand, for every possible failure | cannot be shown; the guard makes it so | the program |

The first lot of each workshop is done once. The very first is done twice, and what differs between the two is counted.

Each run stores the new failures it was tested with: `states` holds what was really wrong and what every plan leads to, `sensor_values` what the robot measured.
Both come from the simulated workshop that was stored for the check for room.

## What speaks against the test

- **The rule of the program for "false" is close to how false entries were drawn**: own tries since the change, none of which worked. The program counts what the robot itself tried in the newest 100 failures, and
  the workshop changes after every 100. So the program alone has it easier here than in life.
- **The new entries are written in a strict form** ("cameras_apart below 6"). Free sentences would be harder to translate, and perhaps harder to check.
- **36 entries are few.** More cannot be drawn in this workshop. Nothing here says what happens with hundreds; part B does.
- **The guard stops what breaks the demand by construction**, so guarded notes get these entries for free.
- **Notes also get a program's help**, because they may look up whether a condition can be true. That is the rule of the test: the same look-ups for everybody.
- **Lots of the same workshop resemble each other**, because there are few kinds of failure. Three workshops say nothing about others.

## The files

`run_trust_test.py` carries out the runs, `count.py` counts them, `test_trust_test.py` and `test_count.py` test both. `written_forms` holds the notes that were written once as Python or rules; the runs of a workshop share them. `trial` holds the runs that do not count.
