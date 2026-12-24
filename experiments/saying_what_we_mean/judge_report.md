# What the judge said

A language model that had not seen the work before attacked steps 1 to 3, as they stood at commit `86b30906a`. Below is its
report, unedited. What was changed because of it is in `README.md`, "What the judge changed".

---

**Verdict**

- Step 1, material and audit: **holds with faults.**
- Step 2, plan: **holds with faults.**
- Step 3, room: **does not hold as headlined.** The numbers reproduce, but on the published checks there is no clear room, and the large room on the harder variant is mostly built in.

**Faults**

1. MUST-FIX, README, "22 % errors against 0 %". The 0 % method was shown the changed check. The change is random, unstated, and kept only if it flips at least two verdicts, so no method without that information can reach 0 %. This shows that information was withheld, not that a better way of writing a goal has room. "The simplest method" also changes meaning: without the plain sentence for "5 %", with it for "14 %" and "22 %".

2. MUST-FIX, README, "Without those end states the errors are 22 % ... and 13 %". `overlap.py` removes only the identically named state. "all steps, drawn again" repeats "all steps" and stays in when the other was asked about. Removing both gives: judging 23.0 % without questions and 15.7 % with; Python 24.5 % and 19.2 %. The gains are about 7 and 5 points, not 9 and 8 (or 15 and 13). `design.md`'s split into halves must also keep such twins together.

3. MUST-FIX, README, "There is clear room", as support for the long run. The plan's main result leaves out "one part does not matter". On the other five tasks, error with three questions is already 3 % (judging) and 4 % (Python). With the twins removed it is 10 % for both, all from one task. The trial shows little or no room for EQL over either.

4. MUST-FIX, README, "Ten of the twenty tasks were drawn by lot". I found no program or seed that draws them; the only lot draws the twenty. The ten are exactly the rows marked "yes" under "shown in the simulator". They hold 6 of the 7 wrong, incomplete or stricter checks (about a 6 % chance for a random ten of the 18 without history). Show the draw or withdraw the claim.

5. MUST-FIX, README, "best possible ... 4 %" (published). This floor is two failures of the reference itself. One told check gave no usable answer on HotDogSetup (8 decisions counted wrong); another rejected "all steps" on MaximizeFreezerSpace. The hidden check itself scores 0 %, so "5 % against 4 %" is not distance to the best possible. Say so.

6. MUST-FIX, `design.md`, part two, hypothesis 2, "all with reading back". The method list gives reading back only to the variants with questions. E+plan and S+check have none defined, so the compared gains are undefined or mix questions with reading back.

7. MINOR, README, "What is left is mostly numbers nobody was told". The Python check also rejects a correctly finished CandleCleanup ("all steps"), and judging rejects an upside-down jar the check accepts. Neither is a number.

8. MINOR, README. It never says plainly that writing the goal in Python did no better than no written goal in any row pair by much, and was usually worse (7 % against 5 %, 23 % against 15 %, 13 % against 11 %). It does say that EQL was not tried.

9. MINOR, `audit.md`, "one in three". Several verdicts are debatable (below). "Stricter" for a 15 cm "next to" is a threshold any check needs.

10. MINOR, `design.md`. "The same four kitchens" for A is undefined, since each written goal picks its own. EQL gets 4 000 extra prompt tokens despite "the same budget". "Stricter" checks belong to neither reporting group. The cost uses 3 400 and 2 800 tokens read, but runs with questions read about 4 500 and 3 900. The planner timings for 5 and 8 things have no script (my own 5-item set-up took 3 s, not 14).

11. MINOR, README, "not spoiled". The from-memory guess for StackBowlsInSink was nearly right. A model saying it does not remember is weak evidence.

12. MINOR, README, for newcomers: "order", "instruction" and "title", and "end state", are used before they are made clear. It also lists `judge_report.md`, which is not there yet.

**Audit: checks read against their instructions**

- Agree: ClearSinkArea (wrong), HotDogSetup (stricter, the touching rule), WashLettuce and MultistepSteaming (history), and as fits StackBowlsInSink, MaximizeFreezerSpace, ArrangeBreadBowl, CandleCleanup, RefillCondimentStation, RetrieveMeat, AddLemonToFish, RetrieveIceTray, FryingPanAdjustment, AddIceCubes, MoveToFreezerDrawer.
- Mostly agree: OpenFridgeDrawer. 70 % is not "fully", though this is also a number choice.
- Debatable: DistributeChicken, SetBowlsForSoup, RemoveSteamedVegetables. "On the dining counter" may only identify which plates, not require them to stay there.
- Disagree, mildly: PlaceDishesBySink as "stricter".

**What holds**

- My recomputation of both decision files matches the README tables; ranges agree to about a point.
- The counts 364 of 365, 352, 314 and 30 match the saved tables.
- End-state names and verdicts are not put into any prompt; only the "told" method sees the check.
- Labels come from the benchmark's check in the published runs, apart from the disclosed hand removal of two states and the rule excluding mishaps. In the harder variant they come from a modified check, sometimes with an added rule of this work's own.
- The smallest planner runs, gave correct answers on my two small probes, and looks sound by reading.
- The plan's hypotheses mostly state what would refute them. Part two hypothesis 3 can hardly be confirmed at that size, as the plan admits.
- The 21 tests pass.

**Not checked**

I ran no simulator and no language model. So I did not check that tasks open, the saved end states, the "shown in the simulator" findings, the repeat of old verdicts, disk use or timing. I did not check licences or claims about papers. I did not read every test or all of the kitchen code. I changed nothing in the repository.
