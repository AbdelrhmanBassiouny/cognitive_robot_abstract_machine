# Growing rules, stage 2: the long run

Which kind of memory still helps a robot after 300 failures, and does not break what it knew after 30?

**State.** This is the design and the check for room, of which only the pilot has run. The long run itself has not been started. Solutions 1, 2 and 9
are written; 3 to 8, the second robot, the test of the reasons and the videos are designed here but not written.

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

## Measures

**Main measure.** Points per 100 failures in the exam after 300: 100 fresh failures of the third period, one plan
each, nothing learned meanwhile. **Main comparison:** the EQL rules (6) against the better of notes (2) and Python
program (5) (picking the better one afterwards leans slightly against the bet, and is meant to), paired by failure, with ranges from redrawing workshops and failures.

**Also:** the exams after 10, 30, 100 and 200; the share solved and the share broken; points in the stream; earlier
exams taken again after 300, for what is still true; the second robot after 0 and 30 of its own failures; tokens and
time. *Is the reason the true one?* For 100 decisions the named cause is taken away in the simulation: with a true
reason the first try then works. Only the main measure decides; a good result elsewhere does not replace it *(reader)*.
The exams after 10 to 200 have 25 failures per workshop and are for the curve only. *Still true* is an earlier exam failure whose best plan
is the same in the world of the third period.

**The bet loses if** notes or the Python program do as well after 300 failures at the same cost. The margins stand under
"Size and cost", which is written after the check, before the long run.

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

**Counted.** The plan, the counting program and later the runs are in [../check_for_room](../check_for_room). All five
(notes, no memory, told the facts, learned trees, best possible) take workshops 3 and 4. The model without memory and the one that is
told the facts only take the last exam (`--only-last-exam`), since they learn nothing. The best possible is worked out from workshops
1 to 4.

All numbers are points per 100 failures in the exam after 300, both workshops together, 200 failures. The 95 percent
ranges redraw the failures and not the workshops: two workshops say nothing about others.

| question | answer that lets the long run go ahead |
|---|---|
| Is there room? | notes at least 10 below the best possible |
| Is it room for a *memory*? | notes at least 5 below the model that is told the facts |
| Is there anything to remember? | notes better than no memory, with the whole range above 0 |

If one fails, the workshop is changed and the check repeated with new seeds. The notes prompt is not changed after this check.

**Pilot, not counted.** These three requirements were committed before any run of the final world, for workshops 1 and 2.
The runs then began before there was a plan file that somebody else had checked, and without every prompt being saved. They were
broken off when the notes were at failure 104 of workshop 2. In workshop 1 the notes reached 25.0 points, the model that is told
the facts 36.0, the learned trees 14.8, no memory -5.8; the best possible was 20.0 above the notes. So whoever wrote the
plan expected the three answers to be yes. Afterwards the notes got the look-ups; world, requirements and the other prompts
are the same.
