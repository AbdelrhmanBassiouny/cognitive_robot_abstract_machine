# Growing rules, stage 1: can a language model be asked for a rule?

A robot that fails can ask a language model for one new rule and keep it. Before a long experiment on that,
this folder tests the single step: one question, one rule.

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
