# What EQL and its rules can do today

EQL is the query language of this repository. It is built **on top of** Python, not beside it, as SymPy is for formulas. In plain Python, `part.temperature > 70` is worked out and gone. In EQL it stays an object that a program can look into. So the promise is: **write a condition once, and use it in many ways.** This folder tests that promise by running it, with no language model and no paid calls.

## Result

**The promise holds, as long as a condition only compares facts. It mostly ends where a condition calls a plain Python function.** Of 1,276 goals written earlier by a language model, all of which call such functions, four of seven uses work as they stand, one of them only partly. After a program had replaced those calls by plain facts, the other three worked too, for 7 of 10 goals. Nowhere did two uses contradict each other, and no answer that we could check was wrong.

**But the engine has traps.** Among 169 small programs we found 23 ways to get a wrong answer *without any warning*. 6 of them are repaired in pull requests that are not merged yet.

| | |
| --- | --- |
| [`abilities.md`](abilities.md) | every ability: does it work, the smallest program, the limits, the speed |
| [`abilities.json`](abilities.json) | the same for programs; every limit has an `id` to point to |
| [`programs/`](programs/), [`results/`](results/) | the small programs, and what came out of each |
| [`goals/`](goals/) | the 1,276 goals put to seven uses |

Everything was run on the main branch at `2907c671cf`, unless it says *unmerged*.

## One goal, seven uses

The goals say when a kitchen task is done, for example "the kettle stands on the stove and every door is shut". They come from the [second check](../saying_what_we_mean/second_check/) and were written to be *run*, with no thought of other uses. That makes them a fair test.

- **As written**, a goal calls functions such as `gap(thing=mug, other=plate) < 0.1`. These are plain Python; EQL sees only that something is called.
- **Spelled out**, a program has turned each such call into a named fact, a field of one record, as in `record.gap_of_mug_and_plate < 0.1` (the program only numbers the fields). This works for 1,256 of the 1,276 goals.

| use | 1,276 goals as written | 1,256 goals spelled out | compared with |
| --- | --- | --- | --- |
| 1. run on objects in memory | 1,256 right, 9 run but could not be compared | 1,256 right | a reader of our own that does not use EQL's evaluation |
| 2. ask a database | **0**, all stop | 901 right, 355 stop | the same |
| 3. ask a probability model | **0**, all stop | 408 right, 490 give a number too small to check, 358 stop | 4,000 kitchens drawn at random |
| 4. say what was false | names only one of several false requirements in 1,109, all of them in 145 | names something in all 1,256; whether it is all was not counted | our reader |
| 5. put into words | 1,266 give a text; whether it is *good* was not judged here | 1,256 give a text | |
| 6. compare with another goal | **0**, all stop | 898 can be compared, 358 stop | see below |
| 7. changed by a program (a number doubled, then put back) | 1,029 right, 225 have no number | not run | our reader, before and after |

- **What stops the 355**: these goals say that one thing is a little higher than another, `height_of_bread > height_of_board + 0.005`. Neither the translation to SQL nor the one for probability models can do sums. Three more took longer than ten seconds.
- **Do two uses ever disagree?** Memory and database decided the same 14,591 kitchens: no difference.
- **Comparing**: of 1,200 pairs of goals, 647 can hold together, and the example EQL's translator gives fulfils both. 88 exclude each other; for 55 of them we tried every kitchen that matters and found none that fulfils both, the other 33 have too many kitchens to try. 465 pairs were not decided.
- **What had to be written in addition**: the program that reads the goals (246 lines, from the [trust test](../saying_what_we_mean/trust_test/)) and the one that spells them out (232 lines), for all goals together and nothing for a single goal.
- The other goals are faults of the goals themselves: 9 use a name that does not exist, 1 calls a relation wrongly, 9 cannot be read by our reader and 1 is always false or always true. One goal took longer than ten seconds as written.

### Can the lost uses be brought back?

**Yes, by writing the function so that it returns a condition.** Here is one function both ways:

```python
@symbolic_function
def is_hot(*, part): return part.temperature > 70          # EQL sees only a call

def is_hot_as_a_condition(*, part): return part.temperature > 70   # EQL sees the comparison
```

Without the decorator the function gets EQL's variable instead of a part and hands back a condition. Then database, probability, words, reasons, what-if and comparison all work (`programs/written_symbolically.py`, 8 of 8 programs). This is possible for whatever *compares facts*. It is not possible for something that *computes*, such as whether two meshes touch. There the result has to be a stored fact, as in the spelled out goals. Saying of such a function what holds before and after it is possible for actions, but not for conditions.

### Does a robot need more than one use?

We looked at the code of this repository. Questions about what a robot did are asked in memory and, in one experiment (`experiments/src/experiments/querying.py`), also of a database. Open choices in a plan can be answered by different backends. So two uses occur; we found no place that uses one condition in three or more. The conditions that matter most to a robot, such as *can it reach this*, *can it see this*, are Python functions that simulate or compute, and so they lose the other uses. The robot packages use neither the explanations nor rule trees in EQL; `semantic_digital_twin` uses the old learned rules.

## Is it provable, inspectable, queryable, interceptable, and can it be used on itself?

There are three kinds of rules here: rule trees written by hand in EQL; *ripple-down rules*, which are learned case by case by asking an expert for a correction, in the old engine that keeps its conditions as Python text; and the same in a new, unmerged engine that keeps them in EQL.

| | EQL questions and rule trees | learned rules, Python text | learned rules, EQL (unmerged) |
| --- | --- | --- | --- |
| **provable**: shown for all possible cases | with limits: finds the case no rule covers, `60 < temperature <= 70`, a rule that can never fire, and what a change changes. The pieces have to be joined by hand (about 15 lines). Not with sums, `for_all` or steps | only in principle | the same as in the first column |
| **inspectable** | yes | the rules yes, a condition only as text | yes, with a trace of one judgement |
| **queryable**: a question about questions or rules | yes, with a small helper | can search the text | yes, with a small helper |
| **interceptable**: change it while the program runs | yes, between two evaluations, with four traps, below | a condition can be replaced; taking a rule out silently does nothing | yes, and back again |
| **used on itself**: corrects its own rules | a rule can add a rule; older cases are not checked | corrects itself, but **silently breaks older cases** | corrects itself and **refuses a correction that breaks an older case** |

**Changing a question or its rules.** We changed it and compared with one written that way from the start. The same answers came out after adding, changing or removing a condition, adding an exception or an alternative later, all at once or one at a time, at a chosen rule, and after taking a rule out. Not the same:

- a condition added to a question that already has rules: no answers at all, no warning;
- the first conclusion written after its exception: too few answers (repaired in #725);
- `limit` or `a(...)` after the rules: rules are lost;
- a question cannot be copied, so the only undo is the opposite change.

A change *while* answers are being taken counts from the next evaluation on.

## What to watch out for: wrong without a warning

The worst ones; all 23 are in [`abilities.md`](abilities.md#the-limits).

| what you write | what you get |
| --- | --- |
| `50 < part.temperature < 70` | only `part.temperature < 70`. Good Python, wrong in EQL |
| ask a database about three parts in a list | an answer about *all* parts of the table |
| the chance that one part is hot and *another* one cold | 0, because the two are taken for one part |
| why did this rule fire, in a rule with an alternative | the reason of the answer before it (repaired in #726) |
| "what if part 0 had 95 degrees", with a Python function in the condition | the function still sees the real temperature |
| the reason of a conclusion after the fact changed | the old value |
| "hot, or heavy and checked" in words | the same sentence as "(hot or heavy) and checked" |

## Against other ways to keep a condition as an object

Each of these does its own job better than EQL. What EQL adds is that one condition serves several of them.

| | run on objects | database | probability | what was false | words | compare, contradictions | change |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **EQL** | yes, slow | yes, with limits | yes, with limits | the first one | yes, with limits | numbers and truth values only | yes |
| **SQLAlchemy**, conditions for databases | one table yes; over a relation it stops (run) | yes, far more complete | no | no | no, only SQL | no | yes (run) |
| **Python's syntax tree** | yes, at full speed | no | no | yes, all of them, in ten lines (run) | no | no | yes (run) |
| **Z3**, a solver | no, facts have to be handed over | no | no | possible; not run here | no | **yes, also with sums, and with `for all` over listed things** (run in the trust test) | not run |

"Run" means that we ran it, in `programs/without_eql.py` or in the trust test. The other entries of the last three rows are from knowing these tools, not from a run.

## Speed

Seconds; loading the engine is not counted. All sizes are in `speed.json`.

| | size | EQL | plain Python |
| --- | --- | --- | --- |
| two conditions, in memory | 100 / 10,000 / 100,000 parts | 0.008 / 0.75 / 9.1 | 0.000004 / 0.0004 / 0.007 |
| the same, asked of a database | 100 / 10,000 / 50,000 parts | 0.003 / 0.016 / 0.12 | |
| how likely | 1 / 10 / 40 ranges joined with "or" | 0.002 / 0.01 / 0.04 | |
| do they exclude each other | 1 / 10 / 40 ranges | 0.001 / 0.005 / 0.04 | |
| what was false | 3 / 30 / 200 conditions | 0.001 / 0.01 / 0.16 | 0.0000007 / 0.000002 / 0.000007 |
| conclusions, each with its reason | 100 / 1,000 / 10,000 | 0.006 / 0.09 / 0.9 | 0.00008 / 0.001 / 0.02 |
| a tree of alternatives | 10 / 200 / 1,000 | 0.007 / 0.5 / **stops** | |

In memory EQL takes about 1,500 times as long as a Python loop. For ten thousand things the database is the faster way to ask.

## What this does not show

- That the uses are *useful*. It counts what works, not whether somebody needs it.
- Anything about goals people write. The goals come from one language model and are about kitchens at rest.
- That there are no further traps. We found these with 169 programs of our own; whoever looks longer will find more.
- Whether a sentence is good was judged by one reader, for five sentences.
- Looking with a camera as a way to answer a question (#222, unmerged) was read, not run.

## Files, and how to run them

The environment needs the packages `krrood-*` of this repository and Python 3.12. The learned rules in EQL need the branch `experiment/growing-rules`.

```
python run_all.py results/main.json
python run_all.py results/learned_rules_in_eql.json --sources <that branch>/krrood/src --file learned_in_eql
python run_branches.py results/main.json branches.json <a new folder> > results/branches.json
python goals/seven_uses.py > goals/seven_uses.json        # half an hour
python speed.py > speed.json                               # five minutes, with nothing else running
python write_table.py > abilities.md
PYTHONPATH=. python -m pytest --confcutdir=. test
```

A program is a function in `programs/` that returns what *should* come out, worked out without EQL, and what did. `run_program.py` runs one of them. `test/` checks that the table says what the runs say. `workshop.py`, `stored_workshop.py`, `reports.py`, `showing.py` and `comparison_counter.py` are the small world they share.

**Where this folder departs from the rules for code.** `goals/seven_uses.py`, `run_all.py` and `speed.py` catch errors, because an error is a result here and has to be counted; no program catches one. The programs use names of the engine that are private where it has no public ones, which is a limit in the table. `goals/seven_uses.py` adds folders to Python's search path before it imports. `programs/without_eql.py` runs a syntax tree with `exec` and `eval`, since that is what it shows.
