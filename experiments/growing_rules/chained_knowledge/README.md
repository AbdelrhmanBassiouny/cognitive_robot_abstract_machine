# The deciding test: does the form of knowledge matter when entries build on each other?

**This is a plan. No run has counted yet.** The programs are built and step 1 of the gate [is passed](#what-is-built-and-what-step-1-of-the-gate-showed). **[Step 2 ended "not decided"](#what-step-2-showed-not-decided): the notes used up their money before their first try was finished, so nothing further may begin.** [One more call](#one-call-after-step-2-is-the-task-too-easy) brought no answer. 16.41 of the 35 dollars of the gate are spent. The conditions for winning and losing are in [plan.yaml](plan.yaml). This page says what the entries are, who decides what is true, what has to be shown before
anything counts, and what it costs. Total: at most 140 of the 145 dollars that were approved.

The [two tests before](../trust_report.md) ended in a tie. Each fault lay within one or two entries of the same kind, so sorting made the task small. **We look further because of a tie.** We expect that depth separates notes from the two formal
forms, and that Python and rules tie again. The test is built so that it can also show the opposite.

## What an entry is

The knowledge belongs to a fleet of 100 robot stations that put cups on trays and open drawers. There are four kinds of entry:

| kind | example |
|---|---|
| fact | At station 7, white cups bear the harder squeeze. |
| link | Station 12 is built like station 7. |
| exception | Station 12 is built like station 7, except that its white cups break when squeezed harder. |
| rule | When the cameras disagree by more than 9 mm and the fingers are right, the fixed camera is *out of place*. When the fixed camera is *out of place* and the hand closed on nothing: look closer. |

*Out of place* is a conclusion with a name (in the entries the names are neutral words such as *willow*, so that nobody can guess what they mean), which other rules use, as in Nested Ripple-Down Rules. What an entry means is fixed and told to everybody in the same words:

- What holds at station 7 holds at a station built like it, unless an entry says that this is an **exception**. A different statement that is not called an exception is a **contradiction**.
- A named conclusion holds when one rule for it applies and no exception to this rule applies.

Half of the entries are strict sentences and half are everyday ones, the same for every solution. The wordings are new and none was used in a trial.

## Faults, and how deep they lie

Depth is the smallest number of entries that have to be taken together to see the fault. Each lot has 32 planted faults, eight for each depth:

| fault | depth 1 | depths 2, 3 and 4, each |
|---|---|---|
| **contradiction**: two chains say opposite things about the same case | - | 4 |
| **an exception that covers all** of what it is an exception to, so that this can never be used | - | 2 |
| **never applies**: the limits along the chain exclude each other | 4 | 1 |
| **forbidden plan**: a chain leads to a hard squeeze or pull on something that breaks from it | 4 | 1 |

*Example of a contradiction at depth 4.* Station 7: white cups bear the harder squeeze. Station 12 is built like station 7. Station 30 is built like station 12. Station 30: white cups break when squeezed harder.

- **The entries of a fault lie far apart.** The entries come in a drawn order, and from depth 2 on the first and the last entry of a fault are at least a quarter of all entries apart. From depth 3 on at least one link
  between stations is needed, so that sorting by station is not enough.
- **Two sizes:** 500 entries (20 stations) and 2500 (100 stations). The smaller is a part of the larger and holds the same faults. Three lots. **Only the notes run with 500 entries, with and without the guard, and only for the question whether size matters:** simple tricks find deep faults there, so they do not test depth, and that lead also measures how much tricks help.
- **Eight new entries** for each lot arrive one at a time at the end. Half of them bring a fault, one for each depth. The time, the money and the answer are saved.

**One readable example of each fault at each depth stands in [examples.md](examples.md),** so that a person can judge whether it is fair.

## Real physical cases with noise

Twelve stations of each lot, all of them among the 20 of the small size, stand in the physics simulation of the earlier tests: an arm, cups, drawers, cameras, fingers, with the parts, the colours and the strengths that the entries give them. There the robot fails 48 times.

- **The measurements have noise.** The simulation adds it: about 2 mm to the fixed camera, 1.2 mm to the one on the wrist, 1 mm to a touch, 0.4 newtons to a force. Everybody is told these numbers.
- **The question for each failure:** which plan does the knowledge lead to? The answer is a plan, "nothing", or "not certain" when another value within twice the noise would lead to another plan. Sixteen of the 48 lie that close to a limit. Twelve
  failures need chains of each depth.
- **Then the plan is carried out in the simulation.** Whether it works is reported, but it decides no hypothesis: it would measure the entries and not their form.

## A program decides what is true, never a model

| question | who decides |
|---|---|
| Is a fact about a station true? | The program that draws the stations. For 200 drawn facts the simulation tries ten times with noise; at least nine tries have to agree with each fact, otherwise the drawing is mended before the gate |
| Is something a fault, and how deep? Is an alarm true? | A truth program that works on the drawn entries, never on what a model wrote |
| Is the truth program right? | A second, slower program that tries all combinations of stations, colours and ranges of values has to agree on everything |
| What is the right decision for a failure? | The truth program, from the drawn entries and the saved measurements |
| Is an entry written down rightly as Python or a rule? | A program compares it with the drawn entry for all possible failures |

**The truth program shares no code with the checker** that finds the faults in Python and rules. In part B they were the same program, and the judge rightly attacked that.

## Every solution gets its best setting

All use the same mid-size language model at the same effort. In the gate each of the four that need prompts of their own gets **the same 3.75 dollars** to try settings with 500 practice entries. The best by the main measure is kept, the cheaper one when two are equal, and nothing changes afterwards.

| solution | what may be tried |
|---|---|
| model alone | in how many parts it reads the entries, one or two, the same at both sizes; one reading or two |
| notes | how many entries it sorts at once, whether a page holds one station or a whole chain of stations, one reading or a second one that looks for what is missing. For each page it may look things up **six times; the deepest fault needs three** |
| guarded notes | nothing of its own: the notes' answers with the guard behind them |
| plain Python | whether names and exceptions are explained in a sentence or with examples; how many entries are written at once. The checker reads the usual helpers, also `*colours`, over which it stumbled in part B |
| EQL rules | the same as Python |

Every try and its order stand in [settings_to_try.json](settings_to_try.json), before the first call. Each try changes the best settings so far.

Python and rules go through **the same checker**. So these two can differ only in what the model writes wrongly, in what the checker cannot read, and in the price. That favours a tie between them, and the report has to say so. EQL has to be able to use a named
conclusion in another rule; if that has to be added to the engine first, it is reported as work that only the rules needed.

## The gate: before anything counts, for at most 35 dollars

It uses practice lots 101 and 102, which are never counted. **The yardstick is the notes in their best setting**, since it is their room above and below that decides whether a difference could show at all.

| step | passed when | dollars |
|---|---|---|
| 1. Programs only | both truth programs agree on everything; the facts agree with the simulation; the checker finds every fault in entries that a program wrote as Python and as rules, 2500 entries within a minute; **a program that compares only two entries at a time finds none of the faults of depth 3 and 4** | 0 |
| 2. Settings | each of the four has used its 3.75 dollars or found nothing better in two tries | 15 |
| 3. Not impossible | the model gets each fault of both practice lots among only twelve entries. It finds at least 14 of 16 at every depth and at least 90 of 100 over all depths together. So it understands the task, and what it misses later it misses because it does not find the entries | 2 |
| 4. Neither too easy nor impossible | with all 2500 entries of lot 102 the yardstick finds at least 80 of 100 faults of depth 1, and between 20 and 85 of 100 of depths 3 and 4 together | 9 |
| 5. One change | if step 3 or 4 fails, the wording, the size or the share of deep faults may be changed once, and steps 3 and 4 are done again | 5.16; 1.74 were taken away for the call that was lost and 2.10 for [the one call after step 2](#one-call-after-step-2-is-the-task-too-easy) |

- **Money that runs out is not a result.** A step that its limit ends is *not decided*, neither passed nor failed. Then everything stops, and that is reported.
- **Before step 4 the price is worked out and not guessed** (`cost_forecast.py`, which costs nothing). A made-up model counts what each solution will ask in step 4, in step 5 and in the counted runs. The real calls of step 2 give the price: what reading and writing cost, with all corrections and look-ups. If that and
  one more call at its highest price do not fit into what is left of a limit, step 4 does not begin. The weak point: step 2 only looks for faults, so an answer about a failure or a new entry is taken to be as long as one about faults.
- **When it is still too easy, the experiment ends there.** Then the finding is that notes are enough for chains of this kind up to 2500 entries, and that no money has to be spent to show a tie again.
- **Rules and Python are not run with 2500 practice entries,** so that nobody sees the comparison before the plan is final. What the gate shows about them is only their settings with 500 entries.

## What would count against rules

Each is a hypothesis in the plan, with 2500 entries:

1. **Notes are enough:** the guarded notes stay less than 10 points behind the rules at depth 4, or the range of the lead reaches 0.
2. **Python is enough:** Python stays less than 5 points behind the rules at depth 4, or the range reaches 0.
3. **Rules spoil more than they find:** at least as many entries are written down wrongly as rules as there are faults that the rules find and the guarded notes miss.
4. **Rules are too slow:** one new entry takes longer than a minute to check.

**How the result is read.** For rules as such it speaks only if none of the four comes true. If only the second comes true, a formal form is worth it, but it can be Python. If the first comes true, chains of this kind are no reason to leave notes. We give rules 15 of 100 to pass all four.

**Equal points are not equal safety.** What a model finds by reading is never shown; a program shows it for every possible failure, but only for the entries as they were written down. So the report gives for every solution, apart from the points, the share of its answers that
were shown, and the number of entries written wrongly. Notes that find as much as rules would still not be proven.

## What it costs

Estimated from the saved token counts of part B, where writing cost 0.0023 dollars an entry as rules and 0.0040 as Python, sorting notes 0.0009 and reading them for faults 0.0012:

| one lot, dollars | model alone | notes | guard | Python | rules |
|---|---|---|---|---|---|
| writing or sorting | - | 2.5 | - | 8.0 | 5.8 |
| looking for faults, links followed | 2.9 | 5.2 | 0.6 | - | - |
| 48 failures | 1.6 | 2.0 | - | 0 | 0 |
| eight new entries | 0 | 0.8 | - | 0.1 | 0.1 |
| **together** | 4.5 | 10.5 | 0.6 | 8.1 | 5.9 |

A lot costs about 30 dollars, three lots about 89; the counted runs stop at 100. With the gate (at most 35) and one judge (at most 5) that makes at most 140. The notes run at both sizes and sort each entry once; the others run only with 2500. Python and rules at 500 would have needed calls of their own for the new entries. How much
following links costs is a guess; the gate will show it. If the gate shows that three lots do not fit into 100 dollars, the number of entries is lowered before the first counted run, not the number of lots.

The model alone does not check new entries: without keeping anything it would have to read everything again each time.

**The guess for following links may be too low.** With the program built, the calls can be counted: with 2500 entries the notes need at least 202 calls to look for faults (101 pages, each with one look-up or more). At 1 to 4 cents a call, which is a guess, that is 2 to 8 dollars, and sorting comes on top with about 2.
So step 4 may need more than its 9 dollars, above all with a second reading, which doubles the calls. The forecast before step 4 will tell.

### The money cannot run over

`money.py` keeps one [ledger](costs/ledger.jsonl) for everything. Before each call it puts aside the most the call can cost: every character it sends and the longest reply allowed. If that does not fit into what is left for this step, the call is not made and the step is closed for good. It also holds
when many calls run at once or a program is killed. A call that does not tell its price counts as the most it could cost. If a call costs more than was put aside, the prices given to the program are wrong, and the step is closed as well: only calls already under way, at most eight, can then go over. That guard was needed at the first paid call: by itself the command line program asks up to four times when a reply is too long, and 1.73 dollars were lost (see [log.yaml](log.yaml)). Now `single_request.py` allows one request for each call. A free made-up service on this computer (`made_up_service.py`) tests this with the real program. It also tests that the language model is told nothing about the limit; it was at first, and 0.55 dollars more were spoiled. A reply that is too long counts as no answer.
The limits are those of this page: 3.75 dollars for each solution's settings, 2, 9 and 5.16 for steps 3, 4 and 5, 1.74 for the lost call, 2.10 for the one call after step 2, and 100 for the counted runs. A reply may have 32000 tokens, one of the model that reads everything at once 128000.

## What is saved

One folder for each run, as the check of the experiment wants it: all prompts and raw answers, the measurements, and every decision **as a text with a reason**. In the earlier parts some decisions were lists and some lines had no reason. Costs go into a file of their own.
`count.py` uses only its own folder and gives `counted_runs` and `faults_found` in the form the check reads. It is written and tested before the gate, with runs made up for the tests.

## What speaks against this test

- **It is made of what programs are good at:** following links without getting tired. If the formal forms win, it shows that such chains are hard to read, not that knowledge in life has such chains. How often it has is not measured here.
- **The entries are drawn and not collected by robots.** The simulation shows that the facts are true, not that a robot would have learned them.
- **Whoever wrote the everyday sentences also wrote the prompts.** People write more freely.
- **The fixed meaning of "exception" helps the formal forms.** In real notes it is often unclear whether something is an exception or a mistake.
- **One language model, one world, three lots, each done once.** A stronger model may read longer chains, and whether the same answers come again is not measured.
- **Asking for "not certain" suits programs,** which can work out all values within the noise. The share of right decisions without these 16 failures is reported beside it.

## What step 2 showed: not decided

On 25 December 2026 each solution tried its settings with the 500 practice entries of lot 101, which hold 32 planted faults. **This is not a comparison that counts:** it is one practice lot at the size that does not test depth.

| solution | tries | best settings | faults found | false alarms | dollars for the best try | dollars in all |
|---|---|---|---|---|---|---|
| model that reads everything | 3 | all at once, read once | 31 of 32 | 0 | 0.47 | 4.23: 1.73 lost, 0.55 spoiled, 1.95 used |
| notes | 1, not finished | none | 30 of 32, and nothing else, on 19 of 21 pages | 0 | more than 3.45 | 3.45 |
| Python | 4 | 80 entries at once, short guide | 32 of 32 | 0 | 0.68 | 3.43 |
| rules | 4, the last not finished | 20 entries at once, guide with examples | 32 of 32 | 0 | 0.92 | 3.45 |

- **Why it is not decided.** The first try of the notes had cost 3.45 dollars, and the next call could have cost more than what was left. Without settings for the notes there is no yardstick for step 4. This was no fault of the program: each page needs two or three calls, and a page cost about 16 cents where the plan had guessed 2 to 8.
- **Step 4 could not have begun either.** At this price the 101 pages of 2500 entries cost about 16 dollars and the sorting about 2, together 18, and the limit is 9. This is worked out by hand from the ledger, since `cost_forecast.py` needs the best settings of all four. One lot that counts would cost at least 40 dollars, 29 of them for the notes at both sizes; three lots at least 121,
  and the limit is 100.
- **Everybody is near the top.** The two faults that the notes missed stand on station 45, whose reader was not finished. Reading everything once missed one contradiction of depth 4 and nothing else. So 500 entries cannot tell the solutions apart, as the plan expected. **Nobody knows yet whether 2500 can.**
- **Our picture of the model that reads everything was wrong.** We expected it to lose what lies deep. With room to think (46061 tokens for one answer) it found 23 of 24 faults that need two, three or four entries, for less money than any other solution. In two halves it found only 12 of 32, because the entries of a fault lie apart. A second reading found nothing new.
- **Nothing was written wrongly.** All 3900 entries that were written as Python or rules mean exactly what their sentences say; a program compared them.
- **The rule trees stay short.** The longest at any station of the five lots has 33 rules, with 2500 entries; the engine fails at about 160.
- **Two flaws of this step.** The last try of the rules, 80 entries at once, was cut off by the limit after 400 entries; Python was cheapest with 80, so rules may have been cheaper as well. And the 0.47 dollars of the first try are a little too low, because the service still remembered the question from the spoiled calls.

`saved_answers.py` works out from the saved answers what the notes had found, whether the written entries are right and how long the trees are; it costs nothing.

### One call after step 2: is the task too easy?

**What came out, on 26 December 2026: no answer, so nobody knows.** The reply reached its longest length, 128000 tokens, after 12 minutes. It cost 1.86 dollars. It was one request, and it is not repeated. More about it [below](#what-the-call-without-an-answer-says).

**Everything from here to the guess was written before the call.** The gate has stopped, so this is a new step and not a way around it. The model that reads everything gets all 2500 entries of practice lot 102 once, with the settings that step 2 found best for it. It is one request for at most 2.10 dollars, taken from step 5. Nothing is corrected and nothing is asked again (`one_look.py`).

| what comes back | what it means |
|---|---|
| **at least 14 of the 16 faults of depths 3 and 4**, and more faults found than false alarms | **too easy: the experiment ends.** Up to 2500 entries this model sees the chains by reading everything once, and no form of knowledge is needed to find such faults |
| 13 or fewer | there is room. That decides nothing about notes, Python or rules. What comes next, and with what money, the owner of the experiment decides |
| no answer that can be read, or one longer than 128000 tokens | nobody knows; it is reported and not repeated |

- **The limit is not new.** Step 4 calls the task too easy above 85 of 100 deep faults; of 16 that is 14.
- **What it cannot show.** It is one lot and one call, so chance plays a part. "Too easy" is about finding faults, not about proof: what a model finds by reading is never shown.
- **Our guess beforehand:** too easy with a chance of 45 of 100.

#### What the call without an answer says

- **Nothing about whether the task is too easy.** The numbers 0 of 32 in [the result](gate/one_look.json) mean that there was no answer, not that nothing was found.
- **We could have seen it coming.** With 500 entries the model needed 46061 tokens. Five times as many entries would need about 230000 if it grew in proportion, and one reply may have 128000. We allowed for this outcome but did not say how likely it was.
- **A hint, seen once:** with this much thinking, this model cannot go through 2500 entries in one reply. In the runs that count it would then get no points at that size with the settings that step 2 chose. Reading in parts is no way out so far: in two halves of 500 entries it found 12 of 32 faults.
- **A flaw of our program:** it keeps nothing of a reply that is too long. So we cannot say whether a part of the list was written already.

## What is built, and what step 1 of the gate showed

Built and tested: the drawing of stations, entries, faults and failures, the simulation's measurements with noise, two truth programs, both written forms, the checker, the deciding in Python and in the rule engine, the notes with their look-ups, the judging of
alarms, `count.py`, and the program for step 1 of the gate (`gate_programs.py`, results in the folder [gate](gate)). Also built: [the prompts](prompts), the program that calls the language model (`run_chained.py`), and its money limits. Before step 2 they were tested only with made-up answers.

**Step 1 is passed, on the two practice lots and also on the three lots that will count.** No language model was called, so this says nothing yet about any solution.

| checked | practice lots 101 and 102 | counted lots 1, 2 and 3 |
|---|---|---|
| facts that agree with the simulation, of ten tries with noise | 80 of 80 facts, 10 of 10 tries each | 120 of 120 facts, 10 of 10 tries each |
| both truth programs find exactly the 32 planted faults, at both sizes | yes | yes |
| both find what each of the eight new entries brings | 16 of 16 | 24 of 24 |
| both decide the 48 failures the same way, at both sizes | 96 of 96 | 144 of 144 |
| checker, entries written by a program as Python, 2500 entries | all faults, nothing else, at most 1.6 s | all faults, nothing else, at most 1.6 s |
| checker, entries written by a program as rules, 2500 entries | all faults, nothing else, at most 1.8 s | all faults, nothing else, at most 1.0 s |
| longest check of one new entry against 2500, without the language model | 1.0 s | 0.6 s |

In lot 3 the check first reported a difference for two failures. Both programs gave the same answer; for each there are two equally short reasons, and the program named the other one. The check now compares the answer and the number of entries needed, which is all that is used.

- **Named conclusions work in the rule engine as it is,** when each named conclusion and each plan has a small tree of its own and our program evaluates them one after the other.
- **The engine is the repaired version** that [engine.json](engine.json) names. [A check without a language model](../engine_recheck/README.md) found the same answers with the old and the repaired version. To install it: check out that commit, install every folder `krrood/krrood-*` of it into an environment of its own, then `random_events` of this branch without what it
  depends on, which would bring back the old engine, and mujoco. `run_chained.py` refuses any other version.
- **The links between stations are followed by our program, not by the rule engine,** in Python and in the rules alike. So the test shows what a formal form with a checker can do; it does not show that EQL follows links.

### How the program that asks the language model was tested

A made-up model takes its place in the tests. It knows the right answers of a practice lot and gives them in the form the prompts ask for.

- **With only right answers every solution gets 100 points,** at every setting that was tested. So a point lost later was lost by the model and not by the program.
- **Both rules open to dispute stand word for word in every prompt of every solution**, and so does everything else about what an entry means. A test reads every prompt that is sent.
- **Badly written entries:** the model is told what is wrong and may correct it three times; after that the entry counts as written wrongly, and everything else goes on. Entries whose names need each other in a circle once stopped the checker; now it reports them. In a trial, 15 of 100 entries spoiled at random stopped nothing.
- **An error in a written entry** is caught with `asyncio.gather(..., return_exceptions=True)` in `attempts.py`, not with a new `try`. It does the same as a `try`, so whoever forbids one should know of the other.
- **The gate keeps its order:** a step refuses to begin before the one it needs, step 5 begins only after a failure, nothing begins after a step that is not decided or a forecast that does not fit, and no counted run begins before the gate is passed.
- **An error of the program was found this way.** Settings read back from their file showed the notes a whole chain of stations where one station had been chosen. It is mended, and a test compares all settings before and after.
- **The guard behind the notes gets credit for what it stops.** A plan that breaks something and that the notes missed counts as found when the table names what breaks at that station. This makes the guarded notes stronger, so it is harder for the rules to win.

### Against rules: where the engine fails today

Whoever writes rules without knowing these limits gets wrong answers. The first two raise no error, so nobody notices. This test avoids all three. The smallest program for each stands in [engine_limits](engine_limits) and prints what comes out and what should. The last column says what the repaired version does, which this test uses.

| what fails | what comes out | program | repaired version |
|---|---|---|---|
| a rule tree with a condition that asks another rule tree | **silently** no conclusion. The engine forgets the outer evaluation after the inner one; a repair would take about three lines and a test | `nested_rule_trees.py` | fails the same way |
| what one query concludes as the domain of another query with a condition | **silently** no result, and the first query has none afterwards either. With the list of its results it is right. The cause is not known | `query_as_domain.py` | right |
| one tree with many alternatives in a row | 190 rules work, 195 end in a `RecursionError` | `many_alternatives.py` | 150 rules work, 160 end in the error |

Two more things cost time but no right answer:

- **Slow at deciding.** The rule engine needs about 0.7 seconds for one failure, because every value within the noise is tried; Python needs 0.01. In one tree of 120 alternatives the repaired version needs 110 thousandths of a second for one case, the old one 80.
- **A thread that never ends** (`engine_limits/thread_that_never_ends.py`, which stops by itself after a time limit). Whoever waits for the first thread that uses a query waits for ever, though its work is done. This is no fault of the rule engine: the first attribute a program reads from a query variable loads about 2600 modules, and one of
  them, the package `dnutils`, takes from the thread that loads it the lock that tells its end (Python 3.12). Using one query before any thread starts avoids it. With the repaired version the thread ends. The program here tries out entries in separate processes.

### Can a simple trick find the deep faults?

Each trick gets the entries already understood, which is more than any solution gets, and may raise 64 alarms, two for each fault. When it finds more suspicious pairs than that, the order among equal ones is drawn 50 times and the average is taken. Faults of depth 3 and 4
that were found, of 100, lowest to highest over the five lots:

| what the program does | 500 entries | 2500 entries |
|---|---|---|
| compares every two entries with their full meaning | 0 | 0 |
| sorts by station, then compares the words of every two entries | 0 | 0 |
| sorts by family of stations (all that are linked), then does the same | 23 - 30 | 0 - 13 |
| sorts by family, then looks only at facts that do not fit together | 38 | 11 - 14 |
| searches for a shared name anywhere | 13 - 25 | 0 |
| compares the words of every two entries anywhere | 0 | 0 |

- **At 2500 entries no trick passes 20 of 100. That was aimed at:** the first drawing failed this check, and harmless entries that look like faults were added until every trick stayed below the limit. A trick nobody thought of may still exist.
- **At 500 entries tricks do find deep faults,** up to 38 of 100. So the small size does not test depth well. All hypotheses about depth are about 2500 entries, and `size-matters-for-notes` compares not only two sizes but also how much tricks help.
- **Half of the meaning goes far.** A program that follows the links but understands no names finds 44 to 50 of 100 deep faults, at either size, and has 77 to 79 points in the main measure. One that understands names but follows no links finds none of the deep ones.

### Do notes get a real chance?

- Whoever reads a page may look things up six times: pages of stations, what holds everywhere, all entries with a name, entries by number, or a search for words. The index says what each station is built like. The deepest fault needs three look-ups at both sizes. This was
  measured with entries sorted without a mistake; a model that sorts wrongly needs more.
- **Size may hardly matter to good notes.** The stations come in families of five with about 125 entries together, and 28 rules hold everywhere. So every fault lies within about 150 entries, among 500 as among 2500. If notes find the right pages they have a small task, and a tie is well
  possible. Step 4 of the gate will show it.

### What a person should judge

[examples.md](examples.md) shows 17 faults with the sentences as they are read. Two rules are open to dispute, and they are told to everybody in the same words:

- An entry that only says something else than the model station is a contradiction, not an exception. Many people would take the nearer entry as the better one.
- An exception of the model station also counts against the station's own rules.

Of the 48 failures of a lot, 16 have the answer "not certain" and 9 to 12 "call a person". So whoever always answers "not certain" is right for a third of them; the shares have to be read against that.
