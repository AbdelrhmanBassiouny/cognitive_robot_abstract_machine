# What the judge said

A fresh language model that had not seen the work before, asked to attack it. Its report is unedited. What was changed because of it is at the end of `README.md`.

---

**Verdict.** The numbers, the frozen pass rule and the prompts hold up, and the rule as written is passed. But the README claims more than the runs show in four places, and its explanation of the "many meanings" result is contradicted by the saved data.

## Must fix

All paths are under `/home/user/cognitive_robot_abstract_machine/experiments/saying_what_we_mean/second_check/`.

**1. Much of the "room" is there without any hidden wish** (ran).
- On the unchanged checks, `judge-asked` errs 9.0 % and the yardstick 0 %. The yardstick knows the full published check, which no method sees.
- With the wish, the figures are 20.2 % and 4.3 %.
- So the wish adds about 6.9 points to the gap (range 0.6 to 12.8). It adds 6.6 for Python, 7.9 for EQL and 2.7 for the list method, all under the 10-point mark.
- The yardstick with no answers (11.2 %) also beats every language-model method that hears three answers, apart from the "told" controls.

This split is my own analysis after the fact, and it does not undo the pass. The README should still say it beside "There is room". Its caveat mentions only that the yardstick knows the list of wishes.

**2. The "why many meanings did worse" explanation is wrong** (ran). The README says that what is left after a "no" is "mostly narrow meanings".
- On good kitchens, the meanings left accept 52 % (Python) and 46 % (EQL).
- All meanings before striking out accept only 36 %.
- A vote with nothing struck out errs 40 % and 41 %. After striking out it is 30 % and 31 %.

So striking out made the meanings less strict and helped. The data point to the meanings being too strict as first written.

**3. "Goals and questions the model writes are drawn three times" is false for questions** (ran and read). In all 20 tasks the three repeats used identical questions; the question label in `../questions.py` holds no repeat number. So the repeats and ranges do not cover the choice of questions.

**4. "A goal that is not written formally cannot be checked or proven before the robot acts"** is stated as fact (read). `../design.md` says this is untried and "measured, not assumed", and lets a language model check plain notes. Word it as the open question.

## Should fix

- **The `list-asked` comparison changes more than who strikes out** (read). The list method's model also judges every scored kitchen itself, after seeing the answers. The program method's goals are written before any answer or practice kitchen. Say this beside "refuted".
- **"It had the same budget and did not use it"** (read): the method offers no second writing, so it could not.
- **"One repair if the code does not run"** (read, `solving.py`): for many meanings, repair happens only if the whole code or more than half the meanings fail. Other broken meanings are silently dropped.
- **`../design.md`, "worse ... by 9 to 11 points"** (ran): the differences run from 8.6 to 12.0.
- **The "everything the order does not name stays" wish** is worded wrongly in the table (read). The README admits this, but correcting the words would be better. It supplies about 3.0 of the controls' 4.1 points (ran).
- **For a newcomer:** the column "error without a hidden wish" is never explained, though it matters most (see 1).
- **"A program looked through all 4 390 saved answers"** (ran): that program is not in the folder. 4 390 counts shared answers repeatedly; there are 3 051 distinct ones.

## Checked and found right

**Verified by running:**
- My own recount matches the main table: errors, both error sides, tokens, the gap of 15.9, errors on 14 of 20 tasks, and 15.8 with 11 tasks in the 15-task subset. My ranges agree to within resampling noise.
- `count.py` output is identical to `results.json`.
- The wish-kind table and the "18 of 60", "24 of 60" and "26 %" figures are right.
- Both "told" controls decide all 869 cases alike.
- All saved file and state hashes match.
- The plan, counting and solving code, prompts, houses and tasks are unchanged since the freeze commit `efe85bb72`.
- No non-control prompt holds a task's class name, the check's code, the full instruction or wish wording. State-name hits I inspected were the ordinary word "nothing".
- No way of leaving a kitchen is both scored and asked about.
- No decision lacks a usable answer, and no answer is empty or a usage-limit message.

**Checked by reading only:**
- The pass rule in `count.py` matches the plan and `../design.md`.
- The language-model client runs with no tools, in an empty temporary folder.
- Python and EQL get parallel prompts, the same relations and the same questions.
- I read the verdicts for `ClearFreezer` and `CutBuffetPizza` closely and skimmed a few others; I found no wrong scoring. I did not check most tasks.
- I could not verify the interruption times or that no answer was cut off.

I changed nothing in the repository and ran no model or simulator.
