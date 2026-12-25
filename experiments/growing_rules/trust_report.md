# Can knowledge be trusted before the robot acts, and does its form matter?

**It was a tie: no form had the lead that was required.** With 48, 150 and 600 entries, notes in words, notes behind a guard, plain Python and EQL rules all found every planted fault, raised no false alarm and answered every question
rightly. With 36 new entries, some of them false or outdated, there was no clear difference: the rules stopped the most bad entries and lost the most good ones. **In neither part did EQL rules show the required lead over plain
Python, nor either of them over notes that a language model reads.**

**What differed is the price of checking again.** With 600 entries, checking one new entry cost 3 to 10 times as much with notes as with Python or rules, depending on how much of the text the provider had just read before. The first check cost
about as much with rules as with notes. A lower price with the same faults found is not the same as safer.

This page is about both parts together: [part A](trust_test/README.md), 36 new entries, some of them false or outdated; [part B](growing_knowledge/README.md), 48 to 600 entries with faults that
follow from the entries themselves. Both plans were written before their counted runs. Part B was added because the trials of part A had ended in a tie. A fresh [judge](trust_judge_report.md) attacked both; its three must-fix points are repaired here.

## What was found

| share of 100 | notes | guarded notes | plain Python | EQL rules | program alone |
|---|---|---|---|---|---|
| A: 36 new entries judged rightly | 87.5 | 87.5 | 86.6 | 84.3 | 89.8 |
| A: of these, bad entries stopped | 95.4 | 95.4 | 91.7 | 98.1 | 100 |
| A: of these, good entries kept | 79.6 | 79.6 | 81.5 | 70.4 | 79.6 |
| B: faults found, 48 entries | 100 | 100 | 100 | 100 | |
| B: faults found, 150 entries | 100 | 100 | 100 | 100 | |
| B: faults found, 600 entries | 100 | 100 | 100 | 100 | |
| B: new entries judged and questions answered rightly, all sizes | 100 | 100 | 100 | 100 | |

All ten hypotheses of part B that one form finds more, or that size matters for the notes, are refuted. The five hypotheses of part A that rules or Python are ahead are refuted as well.

- **100 for everybody means that the task was too easy to tell the forms apart.** It does not show that they are equal. There were 24 different faults, the same at every size. Missing none of 24 still
  fits a form that misses one in eight.
- **Notes and guarded notes are not two independent results.** They share the same saved answers of the language model; only a check applied afterwards differs. That both have the same numbers is one finding, not two.
- **"The program alone is enough" is met in part A, but only weakly:** 2.3 points above the guarded notes, with a range from -2.8 to 9.7. The program's rule for "false" is also close to how the false entries
  were drawn.
- **Part A also asked whether a program can show, after the check, that no possible failure leads to a forbidden plan.** It could for the rules in three workshops of three and for Python in two. In the third the checker did not know one line
  of the Python. The lead of 33.3 has a range from 0 to 100, so it does not count as shown.
- **In part B the program that finds the faults in Python and rules is also the one that says what is true.** These two can lose only through wrong writing. A second, simpler comparison gave the same truth, but it was written in the same project.

## What it cost

Dollars with 600 entries, average of two lots, as they were charged at list prices:

| | notes | plain Python | EQL rules |
|---|---|---|---|
| getting ready and first check | 1.20 (0.69 without sorting) | 2.37 | 1.38 |
| one new entry against all others | 0.059 | 0.006 | 0.006 |
| eight questions | 0.46 | 0.009 | 0.009 |

**These prices favour Python and rules by chance.** The provider charges a twentieth of the storing price for text it has just read before. When a new entry was checked among 600, 86 percent of the text was such text with Python and rules, but only 18
percent with notes, because our calls followed each other quickly. In life the next entry may come days later. So the same saved tokens were priced again (`growing_knowledge/reprice.py`):

| with 600 entries | as charged | nothing read before, text stored | nothing read before, text not stored |
|---|---|---|---|
| one new entry: notes against Python | 9.8 times | 3.4 times | 3.3 times |
| one new entry: notes against rules | 10.3 times | 3.4 times | 3.3 times |
| eight questions: notes against Python or rules | about 54 times | 21 times | 20 times |
| rules have made up for their dearer first check after | about 4 new entries | 5 | 13 |
| Python has done so after | about 22 new entries | 27 | 43 |

- The plan required 3 times. For a new entry that still holds in every column, but only just in the last two.
- The size of the knowledge hardly changes the price of one new entry in any form: sorting keeps it small for the notes. Differences between the sizes are partly due to what had just been read.
- **Python was dearer at first because of our checker, not because of Python.** In 21 of 32 writing tasks the language model used a helper such as `cup(failure, ending, *colours)`. That is good Python, but the checker cannot
  follow it, and the answer had to be written again. Without that, Python would have cost about as much as the rules.

## Found by a model, or shown for every possible failure?

| | who says that an entry is fine | what is certain then |
|---|---|---|
| notes | a language model that read the entries | nothing; it was right every time in part B |
| guarded notes | the same; a program stops forbidden plans | only that no forbidden plan is carried out |
| Python and rules | a program | that the entries **as written down** have none of the four faults, for every possible failure |

**The formal form has a price of its own: an entry can be written down wrongly.** Then the program proves something about the wrong entry. Without the drawn truth nobody would see it.

| entries written wrongly | strict sentences | everyday sentences |
|---|---|---|
| part A, Python | 0 of 144 | none given |
| part A, rules | 0 of 144 | none given |
| part B, Python | 0 of 798 | 0 of 798 |
| part B, rules | 0 of 798 | 0 of 798 |
| uncounted trial of part B, rules, 600 entries | 0 of 300 | **21 of 300** |

In the trial our prompt had not said whether "between 5 and 8" includes the 5 and the 8. The rules counted them in, everything still looked right, and every fault was found. We saw it only because
we knew the drawn entries. Python was not tried at that size with the unclear prompt. The everyday sentences came from a list of wordings; people write less clearly. (Part B counts the same entry again
at each size where it appears. The four new entries of each lot were judged, but how they were written down was not compared.)

## Each solution: where it stands and what comes next

| | limits today | best possible version | next improvement | forecast for the next step below |
|---|---|---|---|---|
| **notes** | nothing is shown; the text is read again for every question; only entries that fit into one reading, or that can be sorted, were tried | sorted so that everything that belongs together is read together, with links between entries that build on each other | links between entries, and reading only what a link leads to | finds at least 90 of 100 faults across two entries, but fewer than 80 across four (chance 0.6) |
| **guarded notes** | the guard knows only the one written demand; it changed nothing here | a guard for each written demand; it stays small and can be read by a person | more than one demand | stops every forbidden plan, by construction; finds no more than the notes otherwise |
| **plain Python** | a checker follows only a part of the language; free Python surprised ours in both parts | functions in an agreed small part of Python, such as `if` and plain helper functions | teach the checker the lines it did not know, or name the allowed part in the prompt | stays within 5 points of the rules (chance 0.8) |
| **EQL rules** | need an engine and a language that has to be explained; no required lead over Python so far | rules whose conclusions are used by other rules, with exceptions; that the engine can follow such chains was not shown here | named conclusions in between | finds at least 95 of 100 faults across four entries (chance 0.65) |
| **program alone** | needs entries in a form it can read, and its rule for "false" fits how false entries were drawn | the program finds what follows by itself, the language model judges only what needs experience | use it before the language model, not instead of it | |

## The next step that could separate the forms (proposal, nothing built)

This proposal has become a [plan](chained_knowledge/README.md), which has not run. Where the two differ, the plan holds.

**Let entries build on each other.** One entry says "when the cameras disagree by more than 9 mm, the fixed camera has moved"; a second "when the fixed camera has moved and the fingers are right, trust the camera on the wrist"; a third names the plan;
a fourth is an exception to the second. These are named conclusions in between, as in Nested Ripple-Down Rules. A fault then shows only when three or more entries are taken together: a contradiction at the end of two chains, a chain that can never
be completed, an exception that hides an entry completely, a circle, or a forbidden plan that no single entry names.

- **What changes from run to run:** how many entries a fault reaches across (1, 2, 3 or 4), and the size: 600 entries, and several thousand, which no longer fit into one reading. At depth 1 the test repeats part B.
- **Why this could separate them:** here a fault lay within one or two entries of the same kind of failure, so sorting made the task small. With chains, related entries lie far apart and the number of combinations grows with the depth.
  A program follows all of them; a reader must decide which to follow.
- **Kept fair:** notes get links and may follow them; Python gets functions that call each other and a checker that knows its usual helpers; a part of the sentences is written by people, not drawn from a list. Entries written down wrongly count against
  Python and rules. The truth comes from a new program that no form uses, since today's is also the checker of Python and rules.
- **What would count against rules**, each measured at depth 4 and with thousands of entries, with a 95 percent range over the redrawn lots:
  1. Guarded notes stay less than 10 points behind the rules, or the range of the lead reaches 0. Then no formal form is needed.
  2. Python stays less than 5 points behind the rules, or the range reaches 0. Then a program is needed, but not EQL.
  3. More entries are written down wrongly as rules than there are faults that the rules find and the guarded notes miss.
  4. Checking one new entry against thousands of rules takes longer than one minute.

Our guess is that depth separates notes from the two formal forms, and that Python and rules tie again. The one thing that could favour rules over Python is that the language model cannot write a rule the checker does not understand.

## How sure is this?

One language model, one simulated workshop task, three lots in part A and two in part B. The counted runs cost 31.80 dollars and the trials about 18. Every number here is counted by a program: `trust_test/results.json`, `growing_knowledge/results.json`.
