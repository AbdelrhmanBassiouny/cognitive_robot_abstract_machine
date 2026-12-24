All paths are under experiments/growing_rules/. This comes from reading the code and both papers. Nothing was run or changed. Of the papers, the first 100,000 characters of each were read.

**Necessary before the check for room**
1. The exam lies to the model. prompts/decide.md:18 says it may choose 3 plans, but the exam gives one (long_run.py `hold_exam`; `is_exam` is ignored in solutions.py:176). This invites risky plans, inflates the room, and hurts solutions that call the model more than rule solutions. Tell it "one plan".
2. The ceiling is weak. A missing value is -1000 (room.py:66). The trees draw thresholds at random over the whole range, so many splits are wasted (size of effect: suspicion). Use a missing flag or NaN. Period 3 has many causes but little data; train on extra simulated failures until the ceiling stops rising.
3. Add a control: the same model given the true facts as text. Without it, "notes are 10 below" may measure weak reasoning, not weak memory, and the check can hardly fail (suspicion).
4. The criterion is not in the code. room.py prints each workshop separately, not both together. Write the pooled test with its range. Define "better than no memory" (paired range above 0).
5. "No memory takes only the last exam" has no way to run: an exam happens only after that many stream failures, and `--failures 0 --exams 0` examines period 1.
6. Freeze the notes prompt now (see solution 2).

**Necessary only before the long run**
- Solutions 3-8, the second robot, earlier exams retaken, the reason test, videos and half/double scoring are not written.
- Blocks run 5 threads (long_run.py:156). Stage 1 found that the rule engine gives wrong conclusions with two threads. Run 6-8 in one thread or in processes.
- The "same budget" is not enforced anywhere. Set tokens per block, retries included, and report use.
- State the number of workshops and repeats, and a decision rule: what margin is "as well", and what is "same cost". Two or three workshops give no reliable redrawn range.
- Define "best plan known" for several working plans, and whether CALL_A_PERSON after a breakage counts as "a plan known to work".

**Solutions**

**1 No memory.** (a) Clean floor. (b) Only the exam prompt. (c) Item 1. (d) Approved with the change.

**2 Notes.** (a) Free form; can generalise, doubt and forget at once. (b) It learns from only the last 5 failures and never looks back, while 4-7 can. It gets no choice among 7 writing instructions, yet 4-6 take the best of 7. In the other direction, notes_learn.md says "what a colour stands ... what may have changed", a hint about the world no other writer is promised. A malformed change (no "find") crashes. (c) Same number of instruction variants, the same look-ups on past failures, the same hint for all writers or none. (d) Approved with the change.

**3 Similar cases.** (a) Nothing lost or distorted by writing. (b) "Newer first among equals" almost never applies to continuous distances, so it cannot follow changes. It cannot mark cases outdated. (c) Tune a recency weight and k on practice workshops. (d) Approved with the change.

**4 Rulebook.** (a) Published design, rules plus cases. (b) The protocol lists five rule types; AutoManual has six ("special mechanism" is missing, and it matters here). It uses 12 rules, this uses up to 24, which should be called a choice. Merging and ordering calls eat the learning budget. (c) Add the type; count only rule writing against the budget, or give every solution the same total. (d) Approved with the change.

**5 Python program.** (a) Exact, testable on the whole past. (b) A second plan that would also have worked counts as "different". Acceptance after four tries is not stated. "No files or network" is not built. (c) State one acceptance rule, shared with 7. (d) Approved with the change.

**6 EQL rules.** (a) Local corrections cannot silently break old answers; decisions are cheap and traceable. (b) Old rules for swapped colours stay and need exceptions. Rules see the failure, not the plans already tried, so tries 2 and 3 are undefined. It may get up to 5 questions per block against one notes call. It has stage-1 tuning behind its interface. (c) Define tries 2 and 3 (model decides, rules in view); one budget. "Marked outdated" stays as is. (d) Approved with the change.

**7 May rewrite.** (a) Repairs the growth weakness of 6. (b) "Loses none" on noisy replay will reject most merges (suspicion), stricter than 5. (c) The same gate as 5. (d) Approved with the change.

**8 Named concepts.** (a) One correction moves many rules. (b) The world is colour-to-strength classes, exactly a concept's shape. The protocol's example `weak_object` must never reach a prompt. (c) A neutral example. (d) Approved with the change.

**9 Learned trees.** (a) No language model, sees all data. (b) The -1000 problem; no recency; untuned, while 3 is tuned. (c) Fix missing values; tune leaf size and recency on practice workshops. (d) Approved with the change.

**Overall**
- **World.** Three sharp strength bands, fixed per colour, with swaps, favour categorical exception memory (2, 5, 6, 8) over distance and trees. This is acceptable if the report says so. Silent changes disadvantage 3 and 9.
- **Main measure.** It uses third-period failures only, one plan each. "Better of 2 and 5", picked afterwards, leans slightly against the bet; fix the choice beforehand or say so. Stream and second-robot results should not replace it if it disappoints.
- **Small exams.** Exams after 10, 30, 100 and 200 have only 25 failures per workshop (stored_workshop.py:225). "Does not break what it knew" rests on these, and "still true" has no definition.
- **Ceiling.** Not sound yet (item 2). "A little higher", "if anything underestimated" is unproven. A model with physical knowledge could also beat tree estimates.
- **Truth leaks.** None found: solutions get measurements, colour, number and their own outcomes. The model runs without tools in an empty folder. The future program sandbox must not reach the world files, which hold all outcomes.
- **Protocol statements not true of the code:**
  - No test compares a redrawn ending or video; the existing test compares two simulations, and frames are never stored.
  - Time is not recorded, only calls, output tokens and dollars.
  - The second robot's reference post offset is defined and never used.
  - From failure 200 the fixed camera can be out of place again (workshop.py:139). The table does not say so.
  - The bumped cup disappears after failure 99, also unsaid.
- **Missing.** A test that each solution can express the true policy, or an oracle run per memory form. Without it, a loss by 6 cannot be told apart from an interface limit.
