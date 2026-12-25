# The trust test: what can a program find out about goals that are already written?

**Set aside.** The paid part was not run and is not planned any more. The counts below stand. The work goes on in [`../../what_eql_does_today/`](../../what_eql_does_today/), with a better question: not EQL *or* Python, since EQL is built on top of Python, but what a goal can be used for once it is written in a form that programs can look into.

**This is a plan. No language model has been asked anything.** What is reported here was found with free programs only.

The [second check](../second_check/) found that goals in Python and in EQL (this repository's query language) contain equally many mistakes. That leaves out what a goal that is *data* offers: one can ask it which parts were true and which were false, step in while it is worked out, change it, prove things about it, and put it into words. This test is about that. It takes the 2,564 different goals from the second check as they are.

## What we know already, for free

**Being able to look into a goal matters.** EQL brings that along. Python can be given it afterwards, by a program that reads its syntax tree, as long as the goal keeps to a small set of relations.

| | EQL | Python, same relations | Python, written freely |
| --- | --- | --- | --- |
| goals | 1,276 | 1,288 | 158 |
| structure read by a program, and decides every recorded kitchen as the goal does | 1,257 (98.5 %) | 1,229 (95.4 %) | 103 (65 %) |
| read wrongly | 0 | 0 | 0 |
| length of our reader | 246 lines | 560 lines | 335 lines more |

The third column is the first check, where a model wrote Python over the raw facts without any relations. So the gain comes mostly from the *fixed set of relations*. An EQL goal is already a structure. A Python goal has to be turned into one, which took a reader of double the size and leaves out 3 more of 100 goals, mostly those that calculate with coordinates.

A solver (a program that finds out whether conditions can hold together) then took half a minute or less for all goals of one language. It found an example kitchen for every goal but one, and each goal, when run, accepted its example. The one exception can never hold: it wants a drawer to stand open, but in that kitchen no opening is recorded for the drawer, so it always counts as shut. We had not noticed it before.

### The five questions, one by one

| question | EQL engine today | what is missing in the engine | Python with the best tools | decided by construction? |
| --- | --- | --- | --- | --- |
| 1. Do goals exclude each other, or can one never hold? | **not for these goals** (corrected, see below the table) | a check for contradictions that understands relations and `for_all`, and a way to hand conditions to a solver | reader and solver: yes | Yes between the two languages: same solver, same answers |
| 2. Does a goal allow what a safety rule forbids? | **not for these goals** | the same | reader and solver: yes | the same |
| 3. Which facts are to blame when a goal fails? | **partly.** One call names only the first failed requirement: exactly right in 116 of 122 cases with one fact to blame, in none of 241 with two or three. Asked for each requirement on its own: exactly right in 328 of 363, and in the other 35 it named all of them and more | going on after the first failure; naming the object that failed a `for_all` | reader, then each requirement on its own | No |
| 4. Stop, replace or change one condition while it is worked out | **yes**, 2,408 of 2,408 tries came out right, though replacing uses a method with a private name | a public way to replace a condition | rewriting the code: yes, 2,490 of 2,490 tries. A goal whose last line is not a plain `and` (34 of 189) can only have its facts replaced | Yes, both can. We count it as an ability, not as evidence |
| 5. Say the goal in words | **yes**, all 1,257 goals that can be read. No two goals that decide differently got the same sentence. Half have over 94 words, the longest has 6,193 | short sentences; "and" and "or" in one list can be read two ways; words for sums (we had added those) | none of its own. A model can write words, or the goal can be turned into EQL first | No. This is what question 5 of the paid part measures |

**Correction.** An earlier version said that the engine has no check for contradictions at all. That was too much. The part that translates conditions for probability models can be used for it, with two lines of your own: it finds contradictions between conditions that compare one field with one value. It stops at relations, `for_all` and sums, and all our goals have those. If every relation is first replaced by a plain field, it works for them too; this is counted in [`../../what_eql_does_today/`](../../what_eql_does_today/).

Small prints:

- *Tries* were made on the five practice tasks. For question 3 a fact is **to blame** if the goal can hold in no possible kitchen as long as that one fact stays as it is.
- The right answers do not come from the solver. A program tries out every kitchen that matters to a goal: each number at every limit and once between any two limits. This is possible for 1,429 of the goals, and there the solver agreed every time, for the goal and for its opposite.
- `and_` and `or_` take 243 conditions; with 244 Python's limit on nested calls ends the run with an error. In the second check it was about 190, from another starting depth.

### A trap in EQL that we found on the way

Python treats every EQL condition as true. So `0.1 < tilt(thing=cup) < 20`, which is good Python, silently means only `tilt(thing=cup) < 20` in EQL, and `if tilt(thing=cup) < 20:` always goes ahead. No error, no warning. None of the 1,276 EQL goals fell into it, because the model was told not to use Python's own words. A person would not be warned. An error would be the safe behaviour. Nothing was changed in the engine.

## What the paid part would find out

Whether the solver is right is not the question: it is, by construction. The open question is **how often a language model that just reads the goals gets it wrong**, and what that costs. If it is nearly always right, nobody needs structure for this. If it is wrong often, or gets worse with many goals, then goals should be kept in a form that programs can read.

- **Same questions in both notations.** A program rewrites each Python goal in EQL and the other way round, and both versions are run on all recorded kitchens; only pairs that decide alike are used.
- **15 tasks**, one kitchen each. Five tasks were used to try out our programs and are left out.
- **Question 1:** 2, 8 and 24 goals at once, half of the sets with two goals that exclude each other. Only natural goals, nothing planted. In no recorded kitchen do all goals of a set hold, so looking at the records gives nothing away.
- **Question 2:** is there a kitchen in which the goal holds although, for example, the mug lies on the floor? Half yes, half no.
- **Question 3:** failing kitchens with one, two or three facts to blame, among facts that do not matter. The faults are planted.
- **Question 5:** eight kitchens, half of which fulfil the goal; the others miss it by one or two facts. A reader decides them from the words alone.
- **Question 4** needs no language model and is finished above.
- Four tasks have no clashing set of 24 goals (one of them none of 8) and one has no pair for question 2; those are left out for these tasks (`prepared.json`).

The free ways on the 36 questions 1 to 3 of the practice tasks: reading and solving was right on 36 in both languages; running the Python goals on 2,000 changed kitchens on 31; each requirement on its own on 12 of the 12 it can answer (`practice.json`).

**What this cannot show.** The goals come from one model, use ten relations and are about single kitchens at rest. The three kinds of facts to blame are ours. The model gets no tools; one that may write and run a program could do what our reader does. And the kitchen's laws are ours, checked against 647 recorded kitchens.

## Cost

| | calls | tokens read, million | tokens written, million |
| --- | --- | --- | --- |
| 15 tasks | 572 | about 2.0 | about 0.9 to 1.7 |
| test of the program on two practice tasks | 72 | about 0.24 | about 0.1 to 0.2 |
| **limit** | | **4** | **3** |

The numbers of tokens read come from the finished texts (`questions.json.gz`) and the 3,051 calls of the second check, where a call read 512 tokens and 0.56 for each letter. How much the model will write is a guess: 1,500 to 3,000 tokens for each call; it wrote 370 to 2,500 in the second check. For comparison, the second check read 22.4 million and wrote 2.1 million.

## A decision for the user: the solver

Reading and solving needs a solver. We tried **Z3** (free, MIT licence, version 5.5.0). Here it is a separate program that gets plain text; it was only fetched into a temporary folder. **It is not added to krrood or to any project environment, and we do not propose that.** For the paid part it would be used in the same way. Without it, the two ways that solve are left out and everything else stays.

## Files

| | |
| --- | --- |
| `plan.yaml` | the plan of the paid part |
| `conditions.py`, `read_eql.py`, `read_python.py`, `read_free_python.py` | the common form and the three readers |
| `laws.py`, `small_world.py`, `edited_kitchen.py`, `solver.py` | what a possible kitchen is, trying out all of them, making one, asking the solver |
| `two_notations.py`, `trust_questions.py`, `prepare_questions.py` | goals in both notations, the questions, and every text the model would get |
| `ways_to_answer.py`, `step_into_python.py` | the ways that need no language model |
| `look_at_goals.py`, `look_at_free_python.py`, `look_at_engine.py`, `look_at_python_stepping.py`, `try_ways.py` | the counts above, saved in `reading.json`, `free_python.json`, `engine_today.json`, `python_stepping.json`, `practice.json` |

The program that asks the model and `count.py` are written after the plan is accepted.

```
python look_at_goals.py <solver program> > reading.json
python prepare_questions.py ../second_check questions.json.gz > prepared.json
cd .. && PYTHONPATH=. python -m pytest --confcutdir=. trust_test/test
```
