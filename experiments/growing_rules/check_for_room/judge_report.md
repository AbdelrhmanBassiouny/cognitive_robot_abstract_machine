# The judge of the check for room

A fresh reader, a language model that had taken no part in the work, was asked to attack this check and to make it lie. Its report
follows unedited. Its must-fix points were counted again by another program, found to be right, and repaired in `README.md` and
`log.yaml`; of the other points the wrong sentences and numbers were corrected as well.

---

**Verdict: the counted numbers are correct, but the one "no" (requirement 2) and the conclusions drawn from it are not reliable, because the control was told a false fact.**

## Must fix

**1. The control's sign for slippery cups is false.** `long_run/prompts/last_period.md` says: "it slid out, and there is no small lift because it slid out at once."
- In workshops 1-4, period 200-299, all 40 cups whose only cause is slippery have small-lift readings (median load 0.4 N).
- So do all 22 such exam cups in workshops 3 and 4.
- The sent prompt's own example reads `load_in_small_lift: 0.4`.

The model therefore took slippery cups for wobbling ones ("load near 0, lost in the small lift"), or said slippery could not apply, and chose SLOW.
- On the 27 slippery exam cups (including two-cause ones) it scored -4.0 points; notes -0.25, best possible 3.5.
- It broke at least 4 with SLOW (workshop 3: #223, #246; workshop 4: #228, #269). Its reasons in `facts_given_*/decisions.jsonl` show the confusion.

My after-the-fact estimate: keep every other decision, but on the 22 single-slippery cups use SQUEEZE_AND_SLOW for strong colours and call a person otherwise. The lead over notes becomes **5.5 instead of 2.9** (range about -1.6 to 12.6), so requirement 2 would be met. This is not a new run, but the verdict can turn on this one sentence.

The wobbly sign is also doubtful. It says "far below 0 and load near 0", but of 47 wobbly cups with a small lift only 19 have load under 1 N and 13 a change below -2 mm.

These sentences need withdrawing or qualifying: "most of the room is not one of remembering facts", "knowing the true facts hardly helps", and in `long_run/README.md` "a better memory of facts can hardly show itself as long as the model decides". The plan was followed, so report the result, but say the control was faulty.

**2. "When the workshop has changed twice" is wrong.** The exam after 200 uses failures 100-199 (`hold_exam`: `(after-1)//100*100`). The workshop had changed once.

## Should fix
- **Where notes lose.** "Most of the loss is with slippery, overfull and wobbling cups" fits only the 26 calls. Over all 200 failures, stool in the way is the largest cause (best minus notes 8.5 points summed, against overfull 8.0, wobbly 6.0, slippery cups 3.75).
- **Requirement 1 range.** It reaches 8.5, below the required 10. The report gives this caveat only for the missed requirement.
- **Best possible.** The result README never says what it gets: all 25 outcomes on about 1600 other failures, including two extra workshops. No memory gets that. Trained on workshops 3 and 4 only, I get 45.3.
- **Model and effort** are recorded in no `run.json`, plan or README.
- **Size table.** It uses 2.8 standard errors (normal). With workshops as the unit, a t-test needs about 8.4 points at 8 workshops, not 7.2, and 15.2 at 4, not 10.2.
- **Cost.** The 650 dollar row does not follow from the table: 8 x (2+20+15+25) = 496, plus question B 8 x 30 = 736.
- **Exam numbering.** Exams after 100 and 200 tell the solution number 100 or 200, which belongs to the next period. This may distort the curve.
- **Stopping rule.** The plan says a missed requirement means a harder workshop and a new plan. The long README also offers "or question A is asked with this in mind".

## Checked and holds
- **Recount** with my own program: best 47.4, told facts 34.5, notes 31.6, trees 11.8, no memory -8.8. Solved, called, in vain and broken counts all match.
- **Leads:** 15.8 (8.6 to 22.8), 2.9 (-4.6 to 10.1), 40.4 (30.6 to 50.1); per workshop 18.8/12.8, 5.0/0.8, 38.5/42.2.
- **Outcomes:** every decision matches the worlds.
- **Integrity:** all file hashes match. Code and prompt hashes equal commit 406a869dce and HEAD. `plan.yaml` is unchanged. The first run started 19:28, after that commit (19:00). Some runs record the later commit e0a828bf, with the same hashes.
- **Other numbers:** 13.0 from 26 calls; breaks 1 and 11; 83 look-ups of 720; 0.53; cost $43.96; notes 283k-347k tokens; main cost sum 183; best possible 46.1 at a quarter and 47.4 at full, with choices identical to the stored ones.
- **Leaks:** none found. Notes learning prompts contain only stream failures, no truth fields appear, and best possible never trains on the fold it judges.
- **Films:** 77 re-simulated films of random failures, 0 mismatches in states or outcomes.
- **Query language claims:** my trial confirms them (`!= None`, two measurements and arithmetic are refused; an empty conjunction is detected). 15 of 24 attributes can be missing.

## Not checked
The pilot numbers, that someone else checked the plan, push time, shares 0.5 and 0.75, machine-time estimates, `sensor_values` files, and which model answered.

My scripts are in `/tmp/claude-0/s/080617248983/scratchpad/judge_room/` (`r.py` recount, `t.py` and `x.py` slippery evidence, `q.py` estimate). I changed nothing in the repository.
