# The fresh reader's report, unedited

A language model that had not seen this work before read the plan of 24 December 2026 (commit `5d86ba611`) and argued for each method in turn.

---

I recomputed the size figures and the errors from the saved room-check decisions, and checked the LLM+P and CycleSQL claims in the papers. I changed nothing and ran no model or simulator. I did not check TiCoder, the token costs, or whether enough long tasks exist.

## The eight methods

**1. No written goal.**
- *For it:* it can use common sense on every kitchen. With three questions it already had the lowest error in the trial: 11 %, against 13 % for Python.
- *Unfair:* P+ and E see four more practice kitchens and may correct themselves; A? may not. The cost table also gives judging one kitchen and one run, but written goals three repeats, although the plan promises three "for everything a language model writes".
- *Cheap change:* let it write its rule in plain words, see the same four kitchens, revise once, then judge. This is the missing rival: it separates "writing it down" from "a formal language".

**2. The plain sentence.**
- *For it:* it costs almost nothing.
- *Unfair:* `judge.md` and `python_check.md` ask for doubts, then say "Think briefly", and never say what to do with them.
- *Cheap change:* add a second frozen variant: "then decide as this person most likely would". Also try the sentence before the questions, where doubts could guide what is asked.

**3. Python check.**
- *For it:* the model knows the language well, and it can express any number or exception.
- *Unfair:* the promised named relations are not in `python_check.md`, which gives raw fields. EQL gets a 4 000-token manual. Its examples could teach household sense ("upright, not on the floor").
- *Cheap change:* same relations, same number of examples with the same content. Run its read-back on what the code does, not only on the model's own words for it.

**4. EQL read back.**
- *For it:* its sentence is made by a program, so it cannot flatter the condition. That is its real advantage.
- *Unfair:* it is untried and unfamiliar to the model. If its relations carry built-in numbers chosen after seeing the checks, it is favoured instead.
- *Cheap change:* freeze the relations before the counted tasks are drawn, and give one repair round for conditions that do not run, for every form.

**5. Steps by the model.**
- *For it:* it can choose exact spots, and it has no goal to mistranslate.
- *Unfair:* the stopping rule makes the tasks harder exactly when it does well.
- *Cheap change:* one self-review without a program, so the checker's own worth shows.

**6. Steps plus checking program.**
- *For it:* up to five repairs with reasons; the strongest practical rival.
- *Unfair:* the checker finds impossible steps, not wrong outcomes. S?+check gets questions, but read-back is not mentioned.
- *Cheap change:* show it the predicted final kitchen and allow one correction.

**7. EQL goal plus planner.**
- *For it:* every plan provably reaches its stated goal, and long tasks should suit it.
- *Unfair:* E?+plan alone is said to get read-back. No repair is described for a goal that has no plan.
- *Cheap change:* the same number of repairs as S+check.

**8. PDDL plus Fast Downward.**
- *For it:* a mature planner and a language models know. The worked example is right: LLM+P failed without one.
- *Unfair:* it gets questions but no stated read-back, and no repair.
- *Cheap change:* give it both.

## Faults, ranked

**Must-fix**

1. **Practice kitchens nearly repeat the scored ones** (`design.md`, "none of them is used for the score"). Both houses use the same recipes. In the trial, end states made the same way got the same verdict in 120 of 129 cases, and 29 of 30 answers gave away a scored verdict. Without those scored states, the gain from questions falls from 15 to 10 points (judging) and from 13 to 8 (Python). The gain survives, but is inflated. Ask about other kinds of end state than those scored.
2. **Hypothesis 1 is close to true by construction.** At step 3 "only asking can reveal it". Test it at step 2 alone; at step 3 report only how much asking helps. "Best against worst" also has no range.
3. **"Range includes 0" is read as "EQL has lost"** (hypothesis 2, and part two). That may only mean too few tasks. Use four outcomes: EQL better, Python better, equal within a margin fixed now (say 3 points), undecided. "As good as" in hypothesis 3 needs the same margin.
4. **The size is too hopeful.** The formula is right: 3.0 to 6.0 points with 80 tasks. But the main result drops tasks with faulty checks and one kind of change. At the audit's rate about 58 tasks remain, giving 3.5 to 7 points; at step 3 about 43, giving 4 to 8. The error with questions was only 11 to 13 %. Also, 3.3 allows for four comparisons, while the refutation rule uses a plain 95 % range.
5. **The main comparison is not fixed.** There are two ways to pick questions, and nobody says which counts. Name one. Add a run where E? and P+? get identical answered kitchens, so that only the language differs.
6. **Stopping rules favour some methods.** "The fault is repaired for all forms, and all are run again" rescues the fragile form after counted tasks were seen: count unusable answers as errors. Dropping step 2 when plain judging does well removes its best results. Part two's rule does the same to S.
7. **"Tested first" (hypothesis 4) contradicts "nobody looks at the comparison before".**
8. **Part two does not say how "put" names a spot.** If planners know only "on" and "in", they cannot obey "within 15 cm" and lose through vocabulary. Give all methods the same choice of spots.
9. **Part two's question hypothesis is tested by the wrong number.** The share of wrong goals does not show that questions help planners *more*. Compare the two gains.
10. **Failed steps:** nobody says who notices and replans. At one in twenty, a 15-step plan runs clean only 46 % of the time. Use one recovery rule for all.

**Nice-to-have**

11. Part two has no power calculation; only 30 tasks have 9 or more steps.
12. None of the ten recipes has more than three moves, so check that 15-step tasks exist.
13. The main measure hides a cost of asking: accepted mishaps rose from 7 % to 31 % (judging). Show both together.
14. Some tasks have one or two end states on one side, so one verdict moves the error by 25 to 50 points. Require at least three of each.
15. The 20 tasks "kept back for a second look" are also the reserve for size.
16. Five judging ways do not cover those listed; I count at least six.

## Already fair

The hidden check labels everything, and no model does. All methods get the same facts. Balanced error, averaged by task, is a sound measure and is computed correctly. Questions are given to all rivals, P+ exists, there is a control without answers, kinds of change are shown apart, and start facts are supplied to all planners. LLM+P and CycleSQL are cited correctly.
