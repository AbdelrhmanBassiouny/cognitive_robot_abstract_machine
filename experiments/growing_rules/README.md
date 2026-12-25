# Growing rules, stage 1: can a language model be asked for a rule?

A robot that fails can ask a language model for one new rule and keep it. Before a long experiment on that,
this folder tests the single step: one question, one rule.

**In short.** Yes, when the language model can look things up before it answers: 29 of 30 rules fitted, in each of two
runs, and no rule that failed a check was accepted. The interactive shell, with fair instructions, got
25 of 30. That difference is too small for 30 questions to prove. The one at the first try, 29 against 22, is not. One
new rule alone helps little.

## Protocol: written before the counted run

**Cases** (`practice_cases.py`). 102 failed grasps of a simulated arm, from the tuning cases of
`experiments/costly_tries` (branch `experiment/costly-tries`). A case holds what the robot measured in the
failed try and in five small tests. What was truly wrong in the simulation is not stored here at all. The
right conclusion is the single repair that made the next try work; where several did, the first in a fixed
order. 69 cases have one. The other 33 only serve as fresh cases for reading the words.

**Questions** (`practice_questions.py`). A program without a language model grew rules on the 69 cases in
three random orders. Every place where its rules were wrong is a possible question; ten per order are used,
spread evenly. The program found an acceptable condition for each, so every question can be answered. The
questions and the rules at that moment are stored in `results/questions`.

**Ways of answering.** The same 30 questions, the same task text, the same meanings of the measurements and
at most ten replies in each way.

| way | what it is |
|---|---|
| shell | the IPython shell of the branch `D-ui` as it is, at a terminal; one line per reply |
| interface | the new `ProgramInterface` without look-ups; four tries |
| look-ups | the same, and up to six look-ups: which recorded cases a draft matches, one case, all rules |

The shell runs whatever is typed, so it runs without network, rights or credentials, and gets the other
cases only after it has closed. It is told what the measurements mean, which it does not say by itself.
It checks that an answer is a condition, not that the condition fits.

If the first three stay cheap, three more ways follow, all with look-ups: the rules shown only in the
condition language, the rules shown only in words, and the rule said in words before it is written.

**Measures.** All ways are judged by the same lines, which read only for which cases the condition holds.

1. *Usable at the first try*, and *in the end*: the answer is a condition.
2. *Fits at the first try*, and *in the end*: it is true for the new case, false for the corner case of the
   rule that fired, and no recorded case that was right changes.
3. *Means what it says*: a reader who sees only the words decides for eight fresh cases, half of them
   matching where there are enough, whether the rule applies. Counted per answer (all eight agree) and per
   case. As a control the reader also reads the words the entity query language makes from the condition.
4. *Helps*: how many cases that were never recorded the rules get right before and after the new rule.
5. Price and number of replies.

**What counts as holding.** At least 90 percent of the answers through the new interface fit in the end, and
no accepted answer may fail a check. Thirty questions can show a difference of about 25 points between two
ways, not less.

One mid-size language model answers and reads. Two questions were used to try the program out before this
was written; no measure was changed afterwards.

*Added while it ran.* The first start lost exactly the answers that failed: when the language model gave up or
used up its tries, the program stopped with an error instead of counting a failure. Asking only those again
would have favoured the interface, so every answer of that start was thrown away, unread except for which had
failed, and all 90 were asked again.

*Added after the run.* Two answers at the shell were lost as well: the shell had accepted their conditions, but
these stop with an error on 12 of the 102 cases, and so did our counting. The exact lines were kept in the error
message. They were typed again by a program, not asked again. Their words and their price are lost, and they
are counted as handed in at the first try, which favours the shell. They are marked `typed_again` in the
results.

## Protocol of the second run: written after the judge's report and before the run

A fresh judge attacked stage 1; `judge_report.md` holds the report as it came. Two of the faults it found touch
the comparison, so the three main ways are asked again.

- **The shell got less help.** Only the instructions of the interface said how to write a condition. The shell's
  instructions now say the same, and what the shell does with Python's own `and` and with missing values.
- **The meanings of the measurements were cut** after the first line, for every way and for the reader. They are
  whole now.

Everything else stays: the same 30 questions, the same language model, the same replies, tries and look-ups, the
same measures and the same rule for what counts as holding. Every way is asked once, and every answer counts.
The answers of the first run are not mixed with the new ones. The second run is the one to go by.

Known weak points of the measures, which stay as they are so that the two runs can be compared:

- *Fits* is no fair race. The interface checks an answer by the same rules it is scored on and lets the language
  model try again. The shell does not. The column shows what each way lets into the rules, not who thinks better.
  *Fits at the first try* is the fairer number.
- *Means what it says* notices large differences only. The judge changed accepted conditions on purpose, and
  eight cases missed 164 of 234 moved limits and 130 of 211 dropped parts.

## Results of the second run

90 answers, 30 for each way, none lost. The range in brackets holds with 95 percent (Wilson).

| way | fits at the first try | fits in the end | reader agrees about all 8 cases | dollars per answer |
|---|---|---|---|---|
| shell | 22 | 25 (66-93%) | 29 of 29 | 0.07 |
| interface | 23 | 26 (70-95%) | 26 of 26 | 0.03 |
| look-ups | **29** | **29 (83-99%)** | 29 of 29 | 0.15 |

- **The judge was right about the instructions.** Told how to write a condition, the shell no longer lost parts of
  conditions to Python's `and`: 13 answers in the first run, none now. Its words and conditions now agree on every fresh case
  (232 of 232, before 180 of 217), and it lets 5 rules in that do not fit instead of 8.
- **With look-ups the step holds**: 29 of 30. **Without them it does not**: 26 of 30 is 87 percent, and 90 were asked for.
  Both as in the first run.
- **Look-ups make the first try better**: better than the shell on 7 questions and worse on none (exact p 0.016), better than the
  interface without them on 6 and worse on none (p 0.031). In the end look-ups lead the shell 4 to 0, which can be chance (p 0.13).
- **Without look-ups the interface is no better than the shell** (3 questions against 2). What it changes is what happens to a bad answer:
  the shell put 5 rules that change a recorded case into the rules, the interface none. It ended 4 times without an answer: three times "I do
  not know", once with all tries used up.
- One rule moved the cases that were never recorded from 47 percent right to 49, in every way.
- As a control the reader also read the words that EQL makes from the condition: 29 of 29 answers and 232 of 232
  cases, in both runs. So the model's own words are no better here than those of a program.

`recount.py`, which shares no code with the rule engine, gives the same result for the 55 accepted conditions of the
interface on all 102 cases.

## Results of the first run

Kept as they were written; only the points marked *(added)* are new. The shell had less help in this run, so its row is no fair comparison.

180 answers, 30 for each way. The range in brackets holds with 95 percent (Wilson).

| way | fits at the first try | fits in the end | reader agrees about all 8 cases | dollars per answer |
|---|---|---|---|---|
| shell | 19 | 22 (56-86%) | 17 of 28 | 0.07 |
| interface | 22 | 26 (70-95%) | 26 of 26 | 0.02 |
| look-ups | 29 | **29 (83-99%)** | 29 of 29 | 0.10 |
| look-ups, rules only in EQL | 29 | 29 (83-99%) | 29 of 29 | 0.13 |
| look-ups, rules only in words | 28 | 29 (83-99%) | 29 of 29 | 0.14 |
| look-ups, words first | 25 | 27 (74-97%) | 27 of 27 | 0.07 |

- **With look-ups the step holds** by the rule set beforehand: 29 of 30 answers fit, and no accepted answer
  failed a check. **Without look-ups it does not**: 26 of 30 is 87 percent, below the 90 asked for.
- Every answer that did not fit in the end came back as no answer, never as a wrong rule. Of the four without
  look-ups, three said "I do not know" and gave a sound reason: only noise tells the two cases apart. One used
  up its four tries.
- On the same questions look-ups did better than the shell in 7 and worse in none (exact p 0.016). Between the
  other ways the differences are too small for 30 questions.
- **The shell let 8 rules in that do not fit**: 4 hold for the corner case and 4 change a recorded case. It
  checks neither. In 5 of the 8 the next point played a part.
- **The shell accepts Python's `and` and then drops everything before it.** `a and b` between two conditions
  becomes `b`, without a word. This happened in 13 of 30 answers. It explains 10 of the 11 answers where the
  condition does not do what its words say, and the two that stop with an error on a missing value. The new
  interface refuses `and` and says what to write instead.
- Through the new interface the words and the condition agreed on every fresh case, 1120 of 1120. The same model
  wrote and read the words, so this shows that they fit together, not that a person would read them the same.
- Showing the rules in EQL, in words or in both made no difference that 30 questions can show. Saying the rule in words
  first did not help either.
- *(added)* As a control the reader also read the words that EQL makes from the condition: 29 of 29 answers, 232 of 232 cases.
- *(added)* 2 of the 22 fitting answers of the shell stop with an error on 12 of the 102 cases. None of these was recorded, so
  they count as fitting, which favours the shell.
- *(added)* One answer of "words first" took 11 replies, although the protocol allows ten: the extra one says the rule in words.
- **One new rule helps little here.** Cases that were never recorded went from 47 percent right to 49, whichever
  way was used. The step works; whether many such rules add up is the question of the long run.

`recount.py`, which shares no code with the rule engine, gives the same result for all 140 accepted conditions
on all 102 cases.

**Limits.** One language model, one task, 30 questions that a simple program could answer too. The shell got one
line per reply and no way to see earlier cases, since it has none.

**Found on the way in the rule engine.** Rules cannot be built or asked in two threads at once: the engine
keeps the tree it is building in one place for all threads, and all conclusions came out wrong. Every question
therefore gets a process of its own.

*(added on 25 December 2026)* The rule engine was found to answer wrongly for many objects at once. [A check of everything that rests on it](engine_recheck/README.md) found no answer and no number that changes.

## Doing it again

`python question_step_report.py results/question_step_second.json.gz` prints the numbers of the second run from the
stored answers, and `results/question_step.json.gz` those of the first.
`python question_step.py --help` shows how to ask again; it needs the command line program of the language
model, and a copy of the `D-ui` branch for the shell. Every answer is stored with all replies, what the program
said to them, for which cases it holds, and its price.
