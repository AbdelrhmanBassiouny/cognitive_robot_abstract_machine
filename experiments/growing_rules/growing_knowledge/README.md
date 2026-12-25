# Growing knowledge: does the form begin to matter when there is more of it?

**Not run yet.** This is part B of the [trust test](../trust_test/README.md). The conditions for winning and losing are in [plan.yaml](plan.yaml).

The trials of part A had shown no difference between notes, plain Python and EQL rules with 36 new entries. **So we looked further because of a tie.** This was decided before any counted run
of either part. In the uncounted trials of part B, too, every form found every fault, up to 600 entries; whoever wrote the plan therefore expects another tie, and a difference only
in what it costs.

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
- **The costs are list prices of one language model.** The notes are read again each time; a provider who charges less for reading the same text again makes this cheaper.

## The files

`prepare_lots.py` draws the lots into `lots`, `run_growing.py` carries out the runs, `count.py` counts them, `test_growing.py` and `test_count_growing.py` test both. `trial` holds the runs that do not
count, made with an earlier wording of the prompts: once with the notes in parts, once with all at once.
