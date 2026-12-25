# Can knowledge be trusted before the robot acts, and does its form matter?

**It was a tie.** Notes in words, notes behind a guard, plain Python and EQL rules found the same faults. With 36 new entries no form was clearly ahead. With 48, 150 and 600 entries every form found every
planted fault, raised no false alarm and answered every question rightly. **EQL rules were nowhere better than plain Python, and neither was better than notes that a language model reads.**

**What differed is the price of checking again.** With 600 entries it cost 5.9 cents to check one new entry with notes and 0.6 cents with Python or rules. The first check cost about as much with
rules as with notes. A lower price with the same faults found is not the same as safer.

This page is about both parts together: [part A](trust_test/README.md), 36 new entries, some of them false or outdated; [part B](growing_knowledge/README.md), 48 to 600 entries with faults that
follow from the entries themselves. Both plans were written before their counted runs. Part B was added because the trials of part A had ended in a tie.

## What was found

| share of 100 | notes | guarded notes | plain Python | EQL rules | program alone |
|---|---|---|---|---|---|
| A: 36 new entries judged rightly | 87.5 | 87.5 | 86.6 | 84.3 | 89.8 |
| B: faults found, 48 entries | 100 | 100 | 100 | 100 | |
| B: faults found, 150 entries | 100 | 100 | 100 | 100 | |
| B: faults found, 600 entries | 100 | 100 | 100 | 100 | |
| B: new entries judged and questions answered rightly, all sizes | 100 | 100 | 100 | 100 | |

All ten hypotheses of part B that one form finds more, or that size matters for the notes, are refuted. The five hypotheses of part A that rules or Python are ahead are refuted as well.

- **100 for everybody means that the task was too easy to tell the forms apart.** It does not show that they are equal. There were 24 different faults, the same at every size. Missing none of 24 still
  fits a form that misses one in eight.
- **"The program alone is enough" is met in part A, but only weakly:** 2.3 points above the guarded notes, with a range from -2.8 to 9.7. The program's rule for "false" is also close to how the false entries
  were drawn.

## What it cost

Dollars at list prices with 600 entries, average of two lots:

| | notes | plain Python | EQL rules |
|---|---|---|---|
| getting ready and first check | 1.20 (0.69 without sorting) | 2.37 | 1.38 |
| one new entry against all others | 0.059 | 0.006 | 0.006 |
| eight questions | 0.46 | 0.009 | 0.009 |

- With notes the price of one new entry was 0.044, 0.058 and 0.059 dollars at 48, 150 and 600 entries; sorting keeps it from growing. With Python and rules it does not grow either.
- Rules have made up for their dearer first check after about four new entries, Python after about 22.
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
| **EQL rules** | need an engine and a language that has to be explained; nowhere better than Python so far | rules whose conclusions are used by other rules, with exceptions, which the engine can follow by itself | named conclusions in between | finds at least 95 of 100 faults at every depth, if the writing is right (chance 0.7) |
| **program alone** | needs entries in a form it can read, and its rule for "false" fits how false entries were drawn | the program finds what follows by itself, the language model judges only what needs experience | use it before the language model, not instead of it | |

## The next step that could separate the forms (proposal, nothing built)

**Let entries build on each other.** One entry says "when the cameras disagree by more than 9 mm, the fixed camera has moved"; a second "when the fixed camera has moved and the fingers are right, trust the camera on the wrist"; a third names the plan;
a fourth is an exception to the second. These are named conclusions in between, as in Nested Ripple-Down Rules. A fault then shows only when three or more entries are taken together: a contradiction at the end of two chains, a chain that can never
be completed, an exception that hides an entry completely, a circle, or a forbidden plan that no single entry names.

- **What changes from run to run:** how many entries a fault reaches across (1, 2, 3 or 4), and the size: 600 entries, and several thousand, which no longer fit into one reading. At depth 1 the test repeats part B.
- **Why this could separate them:** here a fault lay within one or two entries of the same kind of failure, so sorting made the task small. With chains, related entries lie far apart and the number of combinations grows with the depth.
  A program follows all of them; a reader must decide which to follow.
- **Kept fair:** notes get links and may follow them; Python gets functions that call each other and a checker that knows its usual helpers; a part of the sentences is written by people, not drawn from a list. Entries written down wrongly count against
  Python and rules. The truth comes from a program that no form uses.
- **What would count against rules:** guarded notes stay within 10 points of the rules at depth 4 and with thousands of entries. Or Python stays within 5 points of the rules: then a program is needed, but not EQL. Or
  more entries are written down wrongly as rules than there are faults that only the rules find. Or the check of thousands of rules takes too long to be done for every new entry.

Our guess is that depth separates notes from the two formal forms, and that Python and rules tie again. The one thing that could favour rules over Python is that the language model cannot write a rule the checker does not understand.

## How sure is this?

One language model, one simulated workshop task, three lots in part A and two in part B. The counted runs cost 31.80 dollars and the trials about 18. Every number here is counted by a program: `trust_test/results.json`, `growing_knowledge/results.json`.
