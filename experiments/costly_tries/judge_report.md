# Report of the independent judge, unedited

On commit `4d07e2f4b2`, 23 December 2026. The judge had not built the experiment and got only a list of
questions. What was changed because of it is said in `README.md`.

```text
VERDICT: the numbers are correct and reproduce. Several sentences built on them do not hold.

CHECKED AND HOLDING
1. My own counting code matches solved and damaged for every method at "one try left" and "free", and the page chart matches. Ranges keep cup and drawer cases with a shared seed together. At one try (points, 95%):
   source given - order by symptom: solved 4.7 [1.4, 8.2], damaged -7.5 [-11.9, -3.4]
   - fixed order: solved 10.8 [6.4, 15.6]; - careful first: solved 24.5 [17.5, 31.5]
   worthwhile tests - order by symptom: solved 0.5 [-1.9, 2.9], damaged -7.1 [-11.0, -3.6]
   plain LM - order by symptom: solved -4.2 [-9.1, 0.5]; warned -7.5 [-12.4, -2.8]
   Free, source given - careful / fixed / symptom: solved 0.9 / 1.9 / 4.2; only the last range clears 0.
   - Identifiers are unique within a task, not across: 21 counted cases share one (6 check, 9 at strength 0.6). Each shared pair also shares seed, sources and drawn strength/direction, so they are not independent. The correction keys by task, and I found no other cross-task lookup.
2. I re-ran 16 counted cases (my seed; 6 where methods disagree at one try). All non-LM decisions came out identical, and every saved action sequence, the LM's included, gave the same outcome, symptom and measurements. Redrawing seed 3001 gave identical cases and left-out counts.
3. No leak found. Every method receives an object holding the true sources, but only "source given" reads them. LM questions hold no case id, seed or limit. Tuning (1001, 1002), check (2001) and counted (3001) are drawn apart. Source given alone learns repairs for untold sources (disclosed).
4. Order by symptom held up against one stronger rival of mine (nearest neighbours on first-try readings, trained on tuning only, one try): 141 solved / 30 damaged, against 144 / 33.

FALLS OR NEEDS REWORDING
A. "With one try left it broke less: 18 against 33" (page) / "7.1 points less damage". The 33 is from orders tuned to solve, ignoring damage. Order by symptom tuned with damage priced (the frozen price-1 tuning) breaks 8, against 7 for tests (solving 114 and 121). A half damage weight fitted by me on tuning gives a symptom rule with 139 / 14: fewer broken than tests (18), 6 fewer solved. Careful first breaks 9. So this is mostly a solve/damage trade, not something tests bring. It may only be stated as: "a secondary count, no rule set beforehand, against one rival tuned for solving only".
B. Page, "Next step": "both tuned rules tore the handle off 7 of 10 locked drawers; the robot that tested first broke none". True, but careful first, with no source, no test and no tuning, also broke none. The page leaves that out.
C. "Both language models never pay". Holds only for this one mid-size model, medium effort, with no examples. Its whole one-try deficit is on the drawer (59 v 69; cup 76 v 75), and 8 of those come from hard-running drawers (1 of 10 opened v 9), where reading the wiggle needs calibration it never got. It says nothing about language models given what the tuned methods got (102 cases per task). The page never says it saw no example.
D. "Most repairs could be used at once, so the source seldom mattered." I tried all 32 repair sets on all 212 cases. Drawer: yes, "all repairs" solves 71, the most any single try can (71), and breaks 10. Cup: no, "all repairs" solves 60 and breaks 40, while 90 are solvable. The harm comes from squeeze harder and pull harder; the others cost only seconds and hardly interfere. So the small gain is largely a property of this set-up, not of robots.
E. "The clearest one (4.7 points)" (README Limits) is wrong: 4.7 is the weakest of the three rival comparisons (the others are 10.8 and 24.5).
F. "Upper limit": source given is not one. Some single try solves 161 cases; source given solves 154.
G. The pre-specified win rests on the untold sources. On the 180 told-source cases, source given - order by symptom is 2.8 [-0.6, 6.1] (a subgroup, so explanatory only). Tests cannot find untold sources.

5. RULES AGAINST RESULT
- The frozen part 2 rules agree with the "pays / never pays" verdicts as I recomputed them. The README omits the solved-minus-damaged verdict for "finding" (also never).
- Comparisons: about 134 in the main study (54 source given, 54 tests, 24 LM, 2 warning), about 216 more in the strength repeats, plus the later tuning look.
- "4.7 (1.4 to 8.5)" rests on 12 cases against 2, exact p = 0.013. It survives the three-rival condition (all must pass), but not a Bonferroni correction over 9 costs (0.12) or 9 costs x 2 measures (0.23). The protocol said a range that "just clears 0" is unclear without defining "just". I would call it suggestive. At strength 1.7, two of the three one-try ranges start at 0.5.
- "+9.0": post hoc, tuning picked using counted results. I cross-fitted the pick (chosen on one half, scored on the other): still 9.0 [1.9, 16.1] against fixed order at one try, more against the other two. So the selection did not create it. State it as exploratory, to be tested on new cases. The page's "better settings" should say they were picked by looking at the counted results.

7. PAGE, FOR A NEWCOMER
- Headline "solved more tasks only when it had one try left" is false as worded. Told-the-cause solves 24 points more than careful first at 5 to 7.5 minutes, and clearly more than the symptom rule when free. It should say "beat all three simple rules only...".
- "18 against 33" does not name the rival next to the number.
- The text says "in 100", the table "out of 212", both near 154 and 144.
- "Language model" is not explained (which kind, no examples). "Tests first" is not said to do under one test per case on average at one try (0.93).
- "If a broken object counts as one lost task" is hard to parse; say "solved minus broken".

NOT CHECKED / NOT DONE
- That the protocol was pushed before the draw: I saw only commit times (freeze 11:22, counted results 11:36), and the draw is deterministic from its seed.
- I did not re-ask the language model, re-run tuning, run test_success.py, or re-simulate the strength repeats or the check set (I recounted them from saved files).
- My nearest-neighbour rival is crude; a better learner might do more. The damage-weight and 32-set analyses are my own post hoc work.
- No denied permissions, commits, pushes or posts. My worktree is removed. My scripts are in /tmp/claude-0/s/460799073544/scratchpad/jw.
```
