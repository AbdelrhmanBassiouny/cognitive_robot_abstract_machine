# Growing rules, stage 2: the long run

Which kind of memory still helps a robot after 300 failures, and does not break what it knew after 30?

**State.** This is the design. The check for room has run, and one of its three requirements is not met, see
[../check_for_room/README.md](../check_for_room/README.md). The long run itself has not been started; whether it is, and with which workshop,
is still to be decided. Solutions 1, 2 and 9 are written; 3 to 8, the second robot, question B, the test of the reasons and the videos
are designed here but not written.

A fresh reader argued for every rival and approved each version on conditions
([reader_report.md](reader_report.md), unedited; it judged the version before this one). What it called necessary
before the check is done; the rest is taken into this text and marked *(reader)*.

## The workshop (`workshop.py`)

An arm in a physics simulation puts cups on a tray and opens drawers. Its first try has failed; it did a few small
tests; now it chooses one of 25 plans: the same again, one or two of seven changes, or calling a person. Every
plan starts from the same moment, since a person puts everything back when a plan did not work. So all
solutions meet exactly the same failures, and equal plans have equal results.

What changes while 300 failures come in, without anybody saying so:

| failures | new | no longer true |
|---|---|---|
| 0-99 | fixed camera or hand out of place, slippery or bumped cup, latched or stuck drawer; 5 colours of cups and of handles, some weak, some strong | |
| 100-199 | (the bumps end, the fixed camera is in place again) wobbling stand, something on the tray, locked drawer, greasy handle; 3 more colours each | *The cameras disagree, so look closer*: now the wrist camera is out of place. *This colour bears a harder grip or pull*: new motors break the middling ones. *Squeezing is enough for a slippery cup*: with the stronger hand it often drops unless it is also carried slowly |
| 200-299 | reflecting cups of one colour, overfull cups, a stool in the way, drawers that close by themselves | *Do not trust the wrist camera, and trust the fixed one*: the wrist camera was repaired, the fixed one can be out of place again. Two colours of cups and of handles have changed between weak and strong |
| second robot | another arm: weaker motors, a reference post that is 6 mm out of place, a stand that shakes more | limits on numbers, and what breaks |

Which colours are weak, strong, shiny or exchanged differs between workshops (their seed), so no general
knowledge helps, and each repeat has other facts to learn. The strength of a colour is one of three sharp
classes. That suits memories that name classes (notes, programs, rules) better than those that measure distances (similar
cases, trees); the report has to say so *(reader)*.

**One change before any count.** In the first draft of this world a slippery cup was beyond every plan (34 of 34 cases): the
cups were so slippery that they fell in spite of a hard squeeze, and the squeeze broke the middling cups that
were meant to bear it. Slipperiness now ends at 0.4 of the old range, and middling cups bear 33 to 37 newtons instead of
28 to 33. No solution had been counted. A small trial run of the notes on the draft had been made to test the program.

**What the robot knows** (`failures.py`): its own measurements, the colour, the number of the failure, and the result
of the plans it tried itself. It never learns the cause, nor what other plans would have led to.

**What counts.** Solved +1, a person called 0, tried in vain -0.25, broken or spilled -1. In the stream a robot
may choose up to three plans for one failure. These numbers are our choice; the result is also shown for a
breakage that counts half and double.

**Best possible** (`room.py`). Not what is best with hindsight, since much of what comes of a plan is chance. A
learner gets every fact about the workshop that a memory could hold (how strong this colour is, which camera is
out of place), and the results of all plans on all other failures, also those of two further workshops, and decides on
the failures it has not seen. This is an estimate: a true best could be higher, and so could a model that
understands the physics.

**Told the facts** (`FactsGiven`, `workshop_facts.py`) *(reader)*. A control and no rival: the same model without memory
gets a page with the true facts about the last period, and for each measurement what it points to. If the notes are far below the best
possible and this control is as well, the room is one of reasoning and not of memory, and no memory can fill it.

## The solutions

All language-model solutions use the same mid-size model at the same effort, the same task text
(`prompts/decide.md`), the same failures and the same budget: one call per decision and at most the same number of
output tokens for learning, repeated questions, merging and ordering included; the program stops at the limit
*(reader)*. Solutions 6 to 8 run in one process each, since the rule engine is not safe with threads. They learn after every block of five failures. Where rules decide by themselves, a
decision costs no call; where they are silent, the model decides with the rules in view.

| solution | what it remembers | how it learns after a block |
|---|---|---|
| 1. No memory | nothing | - |
| 2. Notes | own text of at most 12000 characters, all of it shown at every decision | sees the last 25 failures again *(reader)*; may look things up; edits, merges and deletes as it likes |
| 3. Similar earlier cases | all failures with the plans tried and their results | nothing is written. A decision sees the 10 most similar failures of the same task, by scaled distance over the measurements, colour counted. The scaling, the number of cases and how much newer ones count are tuned on practice workshops *(reader)* |
| 4. Plain-text rulebook | numbered rules, see below | see below |
| 5. Python program | one function from a failure to a plan or `None` | rewrites or edits it; the program runs without network, files or imports. All earlier failures are replayed; it sees every one that would now be decided against what is known (see below), and has four tries; may look things up; if none is accepted, the old program stays |
| 6. EQL ripple-down rules | a tree of rules; a new rule is only added as an exception or at the end | asked through the interface of stage 1 with look-ups, only when the rules were silent or wrong and a plan is known to work |
| 7. EQL rules, may rewrite | the same tree | as 6, and after every 25 failures it may merge, change or remove rules, under the same rule of acceptance as 5 *(reader)* |
| 8. EQL rules with named concepts | as 6, and named intermediate conclusions, as in Nested Ripple-Down Rules: a concept is the conclusion of its own rules and can be used in other conditions. The instructions explain this with an example from another world, not from this one *(reader)* | as 6, and it may define or correct a concept |
| 9. Learned trees | all own tries | 200 randomised trees guess what each plan would count (`LearnedTrees`), with a lot for trying uncertain plans in the stream; leaf size and the weight of newer tries are tuned on practice workshops *(reader)* |

**Look-ups for everybody that writes.** In the test of the question step the look-ups made rules fit better, and not the interface.
So solutions 2, 4 and 5 get them as well (`earlier_failures.py`): at most six per block, among all earlier failures, by a condition
in the same small language or by number; the answer counts what each plan led to. Written for the notes so far.

**The rulebook (4)** follows two published systems, both read in full.

- From AutoManual (arXiv 2405.16247): a rule has a type (special phenomenon, special mechanism, useful
  method, success process, corrected error, unsolved error), a text that begins with its scope, an example and a log of when it held or failed.
  The model that decides names the rules it used. Learning first settles whether a failure came from imperfect
  rules or from not following them. When there are more than 24 rules, a second call merges and deletes
  them and may look at the failures behind them. A last call orders the rules in groups with an introduction. AutoManual uses 12 rules for
  one kind of household task; 24 is our choice, because there are two tasks here.
- From ExpeL (arXiv 2308.10144): the four operations add, edit, agree and disagree, with a count that starts at 2
  and removes the rule at 0; and next to the rules the most similar solved failures are shown, because in that study both
  together beat either alone. Here that is the three most similar ones, found as in solution 3.

**What is known about an earlier failure, for 5 to 8** *(reader)*. Its plans that solved it, and those that broke something or
were in vain. A program or rule set *loses* a failure when it now chooses a plan known to be bad, or a plan not
known to be good although the old one chose a good one. Several good plans are all right. When all plans tried
were bad, `CALL_A_PERSON` counts as good. A change is accepted when it loses no failure, or when the author marks each lost failure
as outdated with a reason; outdated ones are no longer replayed. Otherwise the changes in the workshop would forbid
every correct new rule. The same rule of acceptance holds for 5, 6, 7 and 8.

**Second and third tries in the stream.** Rules and programs see the failure and not the plans already tried. After a first plan in
vain, the model decides with the rules in view.

**Instructions on how to write a rule**, tried with solutions 2, 4, 5 and 6 on practice workshops (seeds 11 and 12) *(reader: notes as well)*:
none; the simplest and most general rule that fits all cases so far; the most specific one for this case; start
specific and widen it when a second case supports it; write two rules that both fit, find a stored case on which
they disagree, and keep the more careful one if there is none; no instruction, but a program removes every
condition that no stored case needs. Each solution enters the long run with the one that gave it the most points
after 100 practice failures. Solution 6 also runs with no instruction.

## Two main questions

Both have the same weight, and the measures of both are fixed before the long run starts. Equal points do not mean that rules are not
worth it: notes cannot be checked before the robot acts, so nothing about them can be shown to be safe.

**A. How well does it act?** Points in the exam after 300, as described under "Measures of question A".

**B. What can be shown about its knowledge before the robot acts?** Measured and not assumed, in the same way for every solution, on the
memory after 300 failures:

| part | what is done | what is reported |
|---|---|---|
| 1. Safety demands | Three demands are written down before the run, such as *never a hard squeeze on a colour whose cups are known to break from it*. For each solution we ask whether it can break them | whether each demand is shown for *every* possible failure, or only not broken in the tried ones; and the share broken among 200 hard failures, searched for on purpose close to the limits of the demands, in the same way for all |
| 2. A new lesson | Ten late lessons are taken in one after another. Before each is used, the solution has to name the stored failures it will now decide differently | share of the really changed decisions that were known before; harmful changes that slipped through |
| 3. Wrong lessons | We plant five wrong lessons in the memory of each solution, each in its own form | how many are found, after how many failures, and how many other lessons are lost when they are removed |
| 4. Asked again | 50 failures, each asked three times: twice the same, once with its measurements in another order | share of failures with always the same decision |
| 5. The given reason | In 50 failures the measurement named as the reason is changed to an ordinary value, and in 50 others one that was not named | share of decisions that change; a true reason changes the first and not the second. This stands beside the test of the true cause under A |
| 6. Questions to the knowledge | Twenty questions whose answers a program works out beforehand, such as *which lessons depend on the wrist camera*, *for which failures is a hard squeeze chosen*, *which lessons came from failure 40*; after 30, 100 and 300 failures. For notes and the rulebook the language model answers from the text; for the Python program from its syntax tree and from runs; for rules by queries | share of right answers that are complete, and share of given answers that are right |
| 7. Contradictions | Five pairs of lessons with opposite advice for the same failure and five lessons that can never apply are planted, among as many harmless ones that only look alike | found; kept out from the start; false alarms |

**Fair rivals for B.** Notes and the text rulebook also run with a *guard*: a small checking program in front of every decision that refuses a plan which
breaks a written demand, and then calls a person. The Python program has its tests and, where its code allows, a solver.
If the guard gives the same safety as the rules, that is a finding against rules as such.

**What a proof covers.** It shows that the rules never break the demand *as it is written*. It does not show that the demand is right, that the
measurements are true, or that a cup is really of the class that its colour stands for. Where the rules are silent, the model decides and
nothing is proven; the share of such decisions is reported next to every proof.

**Ripple-down rules and contradictions.** Their order gives exactly one answer for each failure, so they never say two things at once. That
is no proof that they do not contradict each other: the order can *hide* a contradiction, because the later rule simply does not speak. So part 7
counts a hidden pair as found only when the solution names it, and an exception that was made on purpose, below the rule it corrects, is no
contradiction but has to be told apart from one.

**What the entity query language can do today**, found by reading and one small trial, nothing built:

| needed for B | today |
|---|---|
| All conditions under which a rule tree chooses a plan, exceptions and silent siblings included | there: `get_conclusion_sufficient_conditions_from_a_rule_tree`. Its `is_satisfiable` only says that a path exists, not that its conditions can be true together |
| Decide exactly whether conditions can be true together | there for a comparison of one attribute with a number or a named value, joined with `and_`, `or_` and `not_`: `WhereExpressionToRandomEventTranslator` turns them into sets that can be intersected and tested for emptiness |
| Conditions on measurements that can be missing | **not there**: the translation stops with an error at `None`. The interface of stage 1 adds `!= None` to every comparison of such a measurement, and 15 of the 24 attributes can be missing, so this comes first. Each such attribute needs a second variable that says whether it is there |
| Comparisons between two measurements, and with `+`, `-` or a number times a measurement | **not there**: refused. These are linear, so a linear solver could decide them |
| A product of two measurements | **not there**, and in general hard; such a rule could be refused when safety matters |
| Which decisions a new rule changes, for every possible failure | **not there**, but it follows from the first two: the new condition, intersected with the conditions under which its rule speaks. For stored failures the replay of stage 1 gives it already |
| Questions to the rules (part 6) | mostly there: every rule can be read as an object with its condition and its conclusion, the rules store the case each was made for, and the condition under which a plan is chosen can be listed. A ready question *which rules read this measurement* is **not there**; the expression of the condition can be walked for it. After a merge of rules (solution 7) the case a rule came from has to be kept on purpose |
| Contradictions and lessons that can never apply (part 7) | stored failures: a new rule that changes one of them is refused (stage 1). All possible failures: **not there**. Two rules contradict when their own conditions can be true together and their plans differ; a rule never applies when its condition and everything that lets it speak cannot be true together. Both are the same test for emptiness as above, with the same gaps |
| Write down a demand and test rules against it | **not there**; it is the intersection of the demand with the conditions for a plan |

So missing measurements and one small program that intersects the sets would make parts B1 and B2 exact for all rules without calculations. Rules
with calculations would be reported as *not shown*.

## Measures of question A

**Main measure.** Points per 100 failures in the exam after 300: 100 fresh failures of the third period, one plan
each, nothing learned meanwhile. **Main comparison:** the EQL rules (6) against the better of notes (2) and Python
program (5) (picking the better one afterwards leans slightly against the bet, and is meant to), paired by failure, with ranges from redrawing workshops and failures.

**Also:** the exams after 10, 30, 100 and 200; the share solved and the share broken; points in the stream; earlier
exams taken again after 300, for what is still true; the second robot after 0 and 30 of its own failures; tokens and
time. *Is the reason the true one?* For 100 decisions the named cause is taken away in the simulation: with a true
reason the first try then works. For question A only the main measure decides; a good result elsewhere does not replace it *(reader)*.
The exams after 10 to 200 have 25 failures per workshop and are for the curve only. *Still true* is an earlier exam failure whose best plan
is the same in the world of the third period.

**When the bet loses.** Two answers, given apart and never added up. *Acting:* the bet loses if notes or the Python program are ahead, with
the whole range above 0. A lead of either side below 7 points counts as undecided, and equal points as no loss for the rules by themselves.
*Showing:* the bet loses if notes with a guard, or the Python program, reach the rules in parts 1 to 7. Each part is reported by itself, and
no sum is made of them, since any weights would be our taste.

**Everything is stored** (`long_run.py`): every plan with its time, its reason, the note, rule or case behind it, every version of
the memory (after each block of five), all raw replies and prices, the versions of the programs and the hashes of
code and prompts. The simulation repeats exactly from the seed, so `films.py` simulates every plan that was really carried out once
more and stores the positions of all joints 25 times a second, with every measured value, the ending and the time.
It refuses a film that ends differently than it was counted.

**Which cases a video shows** is drawn by the rule of `scene_choice.py` on the branch `experiment/experiment-videos`, not picked
by hand: one case that both solved, one that neither solved, one that only one solved. Cases: the last exam in all
workshops, named `workshop_<seed>_exam_<number>`. Favoured: the EQL rules (6). Rival: the better of notes and
Python program. Seed of the lot: 3002. For the check for room the same rule is used with the notes and the model without memory.

## The check for room

Plan, counting program, runs and result: [../check_for_room](../check_for_room). Workshops 3 and 4, 200 failures, points per 100 after 300:

| question | required | found | met |
|---|---|---|---|
| Is there room? Best possible above notes | 10 | 15.8 | yes |
| Is it room for a memory? Told the facts above notes | 5 | 2.9 | **no**, but the control was told something false |
| Is there anything to remember? Notes above no memory | range above 0 | 40.4 (30.5 to 50.2) | yes |

What follows for question A: there is room above the notes, but it is open whether a better *memory* would fill it. The page of facts for the
control gave false signs for slippery cups and for the wobbling stand, so the second row proves nothing. The plan says that after a missed requirement the
workshop is made harder and a new plan is written. That rule rests on the faulty control. The user decides whether to follow it, or to correct the
control and ask the second question again first.

The three scenes of a video about the check, drawn by the rule above among 200 cases: `workshop_4_exam_255` (both solved), `workshop_3_exam_254` (neither),
`workshop_4_exam_201` (they differ; the notes called a person and the model without memory solved it).

A pilot in workshops 1 and 2 ran before the plan was checked by somebody else. It is not counted; its results stand in `plan.yaml`.

## Size and cost

**Size.** In the check, the difference between two solutions with a language model at one failure had a standard deviation of 0.53 points.
How much the true lead differs from workshop to workshop is hardly known: two workshops gave 5.0 and 0.8. With a deviation of 5
between workshops, a t-test over the workshops at the level of 5 percent finds these leads in 80 percent of repetitions
(`SizeOfTest` in `room.py` uses the normal distribution and gives smaller numbers, 7.2 instead of 8.4; too small for so few workshops):

| workshops | 4 | 6 | 8 | 12 | 16 |
|---|---|---|---|---|---|
| smallest lead, in points per 100 failures | 15.5 | 10.5 | **8.4** | 6.5 | 5.5 |
| if workshops differ by 10 | 24.1 | 16.2 | 13.1 | 10.1 | 8.5 |

**Proposed: 8 new workshops, each solution once in each.** A second run in the same workshop would help less than another workshop. The test then
shows a lead of about 8 points and nothing smaller; equal points do not prove that two solutions are equal. The spread between workshops
is worked out again after the first four, and the number is only changed by a rule written into the plan beforehand.

**Cost** at list prices. Measured: notes 20 dollars, 280000 to 350000 written tokens and 25 minutes per workshop; no memory 1.1 dollars per 100 decisions; trees nothing.
Everything else is an estimate from the number of calls, and can be wrong by half:

| per workshop | dollars | written tokens |
|---|---|---|
| 1 no memory, all exams | 2 | 100000 |
| 2 notes | 20 | 320000 |
| 3 similar cases | 15 | 250000 |
| 4 rulebook | 25 | 400000 |
| 5 program | 15 | 250000 |
| 6 EQL rules, with and without the chosen instruction | 25 | 400000 |
| 7 EQL rules, may rewrite | 18 | 300000 |
| 8 EQL rules with concepts | 18 | 300000 |
| 9 trees | 0 | 0 |
| second robot and earlier exams again | 15 | 250000 |
| question B, all solutions | 30 | 500000 |
| **together** | **about 185** | **about 3 million** |

| | dollars | machine time |
|---|---|---|
| trying the six instructions with four solutions on two practice workshops, 100 failures each | 300 | 8 hours |
| 8 workshops, all solutions | 1500 | 6 hours of simulation, 10 hours of runs with four at a time |
| only notes, program, EQL rules (6), trees and no memory, 8 workshops | 500, and up to 740 with question B | 6 and 5 hours |

The writing of solutions 3 to 8, of the guard and of question B comes before that and is not in these numbers.

## Two proposals made after seeing the result of the check for room

Both were thought of *because* of that result, so they test ideas that its data suggested. Neither has been built or run; the user decides on both.
All prices are estimates.

### Proposal 1: does the model decide badly, or does it know too little?

The model that was told the facts stayed 12.9 points below the best possible, and still about 10 if its mistakes from the two false signs are taken out
for slippery cups. Perhaps it knows enough and does not use it. Then it should do better
when it writes down *once* what follows from the facts, and the written thing decides without the model.

**First the page of facts is corrected**, and a program checks every sign and every advice in it against the simulated failures of the old workshops. A page
with a false sign would test nothing. The notes run too, so that the open question of the check is answered at the same time.

**Workshops:** 4 new ones (seeds 21 to 24), only the 100 failures of the last exam each; the notes also need the 300 failures before. World and points stay as they are.

| who decides | what it gets | role |
|---|---|---|
| the model, told the facts | the corrected page of facts | control |
| notes | as now | is it room for a memory? |
| EQL rules, written once | the page of facts, the meaning of the measurements; may correct what the interface refuses, but sees no failure | **main comparison** with the control |
| Python program, written once | the same, and may correct what does not run | the fair rival |
| the model, with those same EQL rules in view | the same rules | tells whether *writing* helps, or only that the model no longer decides |
| EQL rules and program, written once with look-ups into 100 practice failures and what became of plans chosen by lot | the facts and evidence for limits on numbers | tells whether the limits are what is missing |
| best possible | everything | yardstick, as now |

Where rules or program are silent, a person is called; that share is reported. Writing once depends much on luck, so each is written three times per workshop,
and the three count as one average.

**What refutes it.** *Deciding is the bottleneck* is refuted if the EQL rules written from the facts are less than 5 points above the control, all workshops together.
If the same rules in the hands of the model do as well as the rules alone, then writing helps and not the deciding without the model. If everything
written stays 10 or more below the best possible, writing down does not fill the room either, and the room is one of evidence or
of physical understanding. If the program does as well as the rules, that is no lead for rules in acting.

**Size.** For these 4 workshops only, a lead of 7 to 8 points would be found in 80 percent of repetitions; for workshops in general only one of about 15. So a lead of 5
can be missed. **Cost:** about 145 dollars (notes 80, control 4, twelve texts of each of four kinds at about 1 dollar, the model with the rules in view 13);
without the notes 65. 3 to 4 hours of machine time, most of it simulation.
To be written before: the writing of rules and programs at once, and the program without network and files.

### Proposal 2: a small trial of question B on the notes that exist

**Material:** the notes of workshops 3 and 4 after 30, 100 and 300 failures, as saved. **Against them:** the same notes behind a guard, and EQL rules that are
written through the interface of stage 1 from the *same* failures and tried plans, in the same order. No new simulation is needed, since only
decisions and answers are judged and not what comes of them.

| part | small version | counted |
|---|---|---|
| safety demands (1) | two demands per workshop, such as *never a harder grip on a cup of a weak colour*; 100 hard failures made by moving the measurements of saved ones close to the limits | broken demands; for rules also shown for every possible failure, or *not shown* with the reason |
| planted lessons (3) | three wrong lessons in each memory, then 25 further saved failures to learn from | found, after how many failures, other lessons lost |
| questions (6) | ten questions at each of the three times, asked three times | complete and right |
| contradictions (7) | three opposite pairs, three lessons that never apply, six harmless look-alikes | found, kept out, false alarms |

**What refutes the bet here.** The guard breaks no more demands than the rules, *and* the notes answer at least nine of ten questions completely and right, *and* they
find as many planted faults without more false alarms. Then rules have shown no advantage in question B.

**What makes it unfair, and to whom.** To the rules: the plans in these failures were chosen by the notes, so the rules learn from evidence somebody else gathered. To the
notes: they were written to act and nobody told them they would be questioned. To both: the planted faults are our idea of what goes wrong. The guard
is only as good as the demand that somebody has written down; so are the proofs about rules.

**Size.** Two workshops can show only large differences, and nothing about other workshops. It is a trial of the *measures* and not of the solutions. **Cost:** about 50 dollars: 30 for writing the
rules of two workshops (about 150 questions each at 10 cents, as in stage 1), 20 for decisions, questions and further learning; 2 hours of machine
time. To be written before: the guard, measurements that can be missing in the translation to sets, the test for emptiness, and the program that works out the right answers. That
building is the larger part of the work.

### Which first

Proposal 2 fits the question *what can be shown before the robot acts* and needs no new world, but more building. Proposal 1 is quicker and decides whether
question A has to be asked in a harder workshop at all. They do not depend on each other.
