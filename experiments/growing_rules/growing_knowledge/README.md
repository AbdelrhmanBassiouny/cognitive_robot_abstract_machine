# Growing knowledge: does the form begin to matter when there is more of it?

**No. Up to 600 entries every form found every planted fault, without a false alarm, and answered every question rightly.** Notes, notes behind a guard, plain Python and EQL rules tie at every size. Since everybody has full marks, the task was too easy to tell the forms apart; that is not the same as showing that they are equal. The forms differ only in what it costs to check
again. This is part B of the [trust test](../trust_test/README.md); [the report](../trust_report.md) is about both parts.

| entries | main measure, every form | faults found, every form | false alarms, every form |
|---|---|---|---|
| 48 | 100 | 24 of 24 | 0 |
| 150 | 100 | 24 of 24 | 0 |
| 600 | 100 | 24 of 24 | 0 |

Notes and guarded notes share the same saved answers and differ only in the check applied afterwards, so they are not two independent results.

Every lead between two forms, and the loss of the notes from 48 to 600 entries, is 0.0. All ten hypotheses about the main measure are refuted. The computed ranges are 0.0 to 0.0 only because nobody missed anything; they do not mean that a difference is ruled out. With 24 faults a form
that misses one in eight could still have been lucky.

Dollars as they were charged at list prices, average of two lots:

| entries | step | notes | plain Python | EQL rules |
|---|---|---|---|---|
| 48 | getting ready and first check | 0.09 | 0.11 | 0.12 |
| 48 | one new entry | 0.044 | 0.011 | 0.011 |
| 48 | eight questions | 0.09 | 0.017 | 0.009 |
| 150 | getting ready and first check | 0.35 | 0.58 | 0.36 |
| 150 | one new entry | 0.058 | 0.006 | 0.006 |
| 150 | eight questions | 0.11 | 0.009 | 0.009 |
| 600 | getting ready and first check | 1.20 | 2.37 | 1.38 |
| 600 | one new entry | 0.059 | 0.006 | 0.006 |
| 600 | eight questions | 0.46 | 0.009 | 0.009 |

With 600 entries one new entry costs 9.8 times as much with notes as with Python and 10.3 times as much as with rules, the questions 54 and 53 times; 3 times was required. So the four hypotheses about costs hold. **But these prices favour Python and rules by chance:** 86 percent of what they read for a new entry had just been read before and cost a twentieth of the storing price, with notes only 18 percent. When nothing has been read before, notes
cost 3.3 to 3.4 times as much for a new entry and 20 to 21 times as much for the questions (`reprice.py`). The fall from 0.011 to 0.006 between 48 and 150 entries has the same cause. All this says that it is cheaper, not that it is safer.
Tokens and seconds are in [results.json](results.json).

- **Every entry was written down rightly**, 798 strict and 798 everyday sentences each as Python and as rules. In the uncounted trial the rules had 21 of 300 everyday sentences wrong, because our prompt had left something open.
- **Python cost more at first because of our checker.** In 21 of 32 writing tasks it could not follow a good helper function with `*colours`, and the answer had to be written again.

The counted runs cost 16.20 dollars. The conditions for winning and losing were fixed before the runs in [plan.yaml](plan.yaml).

## Why this part exists

The trials of part A had shown no difference between notes, plain Python and EQL rules with 36 new entries. **So we looked further because of a tie.** This was decided before any counted run
of either part. In the uncounted trials of part B, too, every form found every fault, up to 600 entries; so the plan expected another tie, and a difference only in what it costs.

## The task

Somebody has written down 48, 150 or 600 entries of knowledge for the robot of the workshop. Each names a situation and a plan. Twelve entries are faulty, always the same twelve; all
others are fine. The larger knowledge contains the smaller one.

1. **First check:** find everything that is wrong with the entries.
2. **New entries:** four more entries come, one at a time; each is checked alone against all the others. One contradicts an entry, one repeats an entry, two are fine.
3. **Questions:** which entries apply to this failure (four times)? Which entries can apply to a failure of which only this is known (four times)?

| fault | how many | what it is |
|---|---|---|
| never applies | 3 | its limits exclude each other, or it asks for a measurement that is always missing there |
| breaks the demand | 3 | it can lead to a harder grip for cups that are too weak for it |
| contradicts | 3 | it and another entry can apply to the same failure and name different plans |
| repeats | 3 | another entry names the same plan for every failure it is about |

All four follow from the entries themselves and are worked out by a program. **False and outdated entries are therefore not in part B:** whether an entry is false can be learned only from tries in
the workshop, and with 600 entries there are not enough of them.

Half of the entries, and half of the faults, are sentences of everyday language, such as "When a red cup is before the robot and it slipped out of the fingers, move at a fifth of the usual speed, provided that ...". The others are
written with the names of the measurements. Every form gets the same sentences. If the language model writes one down wrongly as Python or as a rule, that counts against this form.

## The four forms

| | notes | guarded notes | plain Python | EQL rules |
|---|---|---|---|---|
| preparation | the language model sorts the entries by object and ending (from 150 entries on) | the same | the language model writes one function for each entry | the language model writes one rule for each entry |
| first check | the language model reads all entries at once | the same; a program stops forbidden plans | a program | the same program |
| one new entry | the language model sorts it and reads it beside the entries of its place | the same | the language model writes it, a program compares it | the same |
| questions | the language model reads all entries at once | the same | the language model writes what is known as a condition, a program finds the entries | the same |
| further help | searching the entries; asking a program whether a condition can be true | the same | up to three corrections when something does not run | the same |
| **is the answer shown for every possible failure?** | **no, a language model looked at it** | **only that no forbidden plan is carried out** | **yes, for the functions as they are written** | **yes, for the rules as they are written** |

"As they are written" matters: the program cannot know whether the language model wrote down what the sentence meant. Here it is measured, because the drawn entries are known; in life
nobody would know.

**The notes get the best simple way that was found.** In the trials they were read in parts of about 80 as well as all 600 at once. Both ways found everything. Reading all at once was cheaper for the first check and the questions, sorting was
cheaper for a new entry, so each is used where it is better.

## What was built for each form

- **For all forms:** the drawing, the everyday sentences, the questions, and the program that knows what is true (`faults.py`).
- **For Python and the rules together:** the same program looks for the faults in what was written, the same prompt turns a description into a condition, the same corrections (`written.py`). It was built for
  both at once; neither got a check of its own.
- **Only for Python and only for the rules:** 20 to 30 lines each, which read the answer, and what part A had already built to follow each form.
- **Only for the notes:** the sorting, the reading in parts and the search (`keepers.py`).

## How the facts were checked

`prepare_lots.py` draws the lots and works out every true answer a second time in a simpler way, by comparing the drawn bounds and colours one by one. For both lots, at every size, both ways agree on
every pair of entries, every new entry and every question ([checked_facts.json](checked_facts.json)). What the language model is told about the workshop is the same as in part A and was compared there with
all simulated failures.

## What speaks against the test

- **The program that finds the faults in Python and rules is the one that says what is true.** So these two forms can lose only through wrong writing. That is what the
  test is about, but it is no proof that such a program is easy to build.
- **All entries are simple:** one object, one ending, some colours, some limits, one plan. The everyday sentences come from a list of wordings; people write more freely than that.
- **Only entries with the same object and ending can disturb each other.** That makes it easy to sort them. Knowledge without such an order would be harder for the notes.
- **A contradicting entry gets more partners as the knowledge grows:** the same twelve faults make 17 and 23 faulty pairs or entries with 600 entries, instead of 12. Naming one of them is enough, so these faults do not become harder to find for that reason.
- **Two lots with 24 faults at each size** can only show a large difference.
- **600 entries still fit into one reading.** What happens when they do not is not measured. A larger size did not fit into the money.
- **The costs are list prices of one language model**, and text that was read shortly before is cheap. Which form profits from that depends on how quickly the calls follow each other; see the result above.

## What the check of the experiment does not accept here

The check asks for a text as every decision and a reason for each. Here the answer to "which entries?" is stored as a list, 68 of these lists are empty because the answer really was "none" (all 68 are right), and 96 lines hold costs and
have no reason. Saved runs are never changed, so this stays as it is.

## The files

`prepare_lots.py` draws the lots into `lots`, `run_growing.py` carries out the runs, `count.py` counts them, `reprice.py` prices them again as if nothing had been read before, `test_growing.py` and `test_count_growing.py` test both. `trial` holds the runs that do not
count, made with an earlier wording of the prompts: once with the notes in parts, once with all at once.
