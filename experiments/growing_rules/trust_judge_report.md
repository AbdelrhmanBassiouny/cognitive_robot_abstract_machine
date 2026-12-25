# The judge of the trust test, parts A and B

A fresh reader, a language model that had taken no part in the work, was asked to attack both parts and their report. Its report follows unedited. It is about the
report as it was in commit `7d288b4ad0`. Its must-fix points were checked by another program (`growing_knowledge/reprice.py`), found to be right, and repaired in `trust_report.md`, the two `README.md` and `log.yaml`; of the other
points the missing sentences were added as well.

---

**Verdict: the scores and the tie in part B hold, but two headline claims do not follow from the data, and the cost advantage of Python and rules depends heavily on which calls happened to get cheap re-read (cached) text, which the report does not say.**

## Must fix

**1. "EQL rules were nowhere better than plain Python" is false as written.** In part A (`trust_test/results.json`, recomputed):
- Rules stopped 98.1 of 100 bad entries, Python 91.7. They also kept fewer good ones (70.4 against 81.5), so the main measure is lower.
- After the check, a program could show that the written demand is kept for the rules in all three workshops, for Python in two.

In part B, rules were cheaper to prepare (1.38 against 2.37 dollars at 600) and needed no corrections. None of the hypotheses was met, but "no required lead was shown" is the most that follows.

**2. "Notes ... plain Python and EQL rules found the same faults" is true only for part B.** In part A the bad entries stopped were 95.4, 91.7 and 98.1, and the good entries kept differed by up to 11 points. Say "no clear difference" for part A.

**3. The cost comparison rests on cache luck.** The saved costs fit this price rule, per million tokens: 4 dollars for new input, 0.2 for re-read input, 10 for output.
- A Python or rules call for a new entry at 600 re-read about 85 percent of its input from cache, warmed by earlier calls.
- Notes paid the double "store it" price for the entries and never re-read them.
- The effect shows in the runs. The first new-entry call at 48 cost 0.020 dollars and the next one, of the same size, 0.007. So the drop from 0.011 (48 entries) to 0.006 (600) is a cache effect.
- In real use a new entry may arrive days later, with nothing cached.

The same saved token counts at 600 entries, priced again:

| | reported | nothing re-read, store price | plain input price |
|---|---|---|---|
| new entry, notes / rules | 10.3 times | 3.4 times | 3.3 times |
| questions, notes / rules | 53 times | 21 times | 20 times |
| rules pay off after | about 4 entries | about 5 | about 13 |
| Python pays off after | about 22 entries | about 27 | about 43 |

The "3 times" hypotheses for a new entry still pass, but only just. The report must give this range and say that re-reading was uneven. The sentence in the part B README that a provider with cheaper re-reading "makes this cheaper" for notes is misleading: such prices are already in the measured costs, mostly to the benefit of the other forms.

## Should fix

- **Say in the main report that in part B the program that finds faults for Python and rules is also the program that defines the truth.** They can only lose through wrong writing. The part B README says this; `trust_report.md` does not.
- **Report the sixth hypothesis of part A** (can a program show that the demand is kept). It is the most direct answer to "can knowledge be trusted before the robot acts", and the main report leaves out its numbers.
- **Make the criteria of the next step testable.**
  - "Takes too long" has no limit.
  - "Faults that only the rules find" does not say compared with which form.
  - The 5 and 10 point lines have no rule for uncertainty.
  - The truth program must be a new one, since today's is the checker for Python and rules.
  - "Which the engine can follow by itself" was not shown here.
- **The forecasts in the report's table** (for example "at least 90 ... fewer than 80, chance 0.6") have no entry or check date in either `log.yaml`.

## What holds

- **Plans.** Since commits `61cacc7a31` and `875f171629`, only READMEs, logs, results and the report changed. Code, plans and `count.py` did not.
- **Part A, recomputed with my own script:**
  - main measures 87.5, 87.5, 86.6 and 84.3, program alone 89.8
  - questions 93.3 and 96.7
  - repeat agreement 97, 86 and 100
  - 144 of 144 entries written faithfully for Python and for rules
- **Part B:** every form found 24 of 24 at each size, with no false alarm, 8 of 8 new entries (also with the exact fault kind) and 16 of 16 questions. Scoring leniency changes nothing here.
- **Faithful writing.** I ran the saved final Python and rules on sampled failures, including values at and near each bound, against the drawn entries. There was no difference in any of the 798 strict and 798 everyday entries per form. The trial's 21 of 300 is in the saved files.
- **Costs as recorded** match, including 9.8, 10.3, 54 and 53 times, break-even near 4 and 22, and 31.80 dollars in total.
- **21 of 32** matches the preparation writing tasks. All 21 first answers used a `*colours` helper. The 24 writing calls for new entries needed no correction.
- **Prompts.** I saw no planted answer given away in the prompts I read. At the first check, notes used no look-up, so the program behind the look-ups did not help them there.
- **Second opinion.** It uses its own comparison of bounds and colours. It shares the table of measurements that are never taken and was written within the same project, so it is a useful check but not a fully independent one. I did not redraw the lots.
