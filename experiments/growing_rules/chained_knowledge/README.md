# The deciding test: does the form of knowledge matter when entries build on each other?

**This is a plan. No run has counted yet.** Everything that needs no language model is built, and step 1 of the gate [has been done](#what-is-built-and-what-step-1-of-the-gate-showed). The conditions for winning and losing are in [plan.yaml](plan.yaml). This page says what the entries are, who decides what is true, what has to be shown before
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
- **Two sizes:** 500 entries (20 stations) and 2500 (100 stations). The smaller is a part of the larger and holds the same faults. Three lots.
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

All use the same mid-size language model at the same effort. In the gate each of the four that need prompts of their own gets **the same 4 dollars** to try settings with 500 practice entries. The best by the main measure is kept, the cheaper one when two are equal, and nothing changes afterwards.

| solution | what may be tried |
|---|---|
| model alone | how many entries it reads at once; one reading or two |
| notes | how it sorts, whether pages follow stations or chains, how links are written, how many links it follows, one reading or a second one that looks for what is missing. For each page it may look things up **six times; the deepest fault needs three** |
| guarded notes | nothing of its own: the notes' answers with the guard behind them |
| plain Python | tables or functions; which part of Python the prompt names as readable. The checker learns the usual helpers, also `*colours`, over which it stumbled in part B |
| EQL rules | how named conclusions and exceptions are explained; how many entries are written at once |

Python and rules go through **the same checker**. So these two can differ only in what the model writes wrongly, in what the checker cannot read, and in the price. That favours a tie between them, and the report has to say so. EQL has to be able to use a named
conclusion in another rule; if that has to be added to the engine first, it is reported as work that only the rules needed.

## The gate: before anything counts, for at most 35 dollars

It uses practice lots 101 and 102, which are never counted. **The yardstick is the notes in their best setting**, since it is their room above and below that decides whether a difference could show at all.

| step | passed when | dollars |
|---|---|---|
| 1. Programs only | both truth programs agree on everything; the facts agree with the simulation; the checker finds every fault in entries that a program wrote as Python and as rules, 2500 entries within a minute; **a program that compares only two entries at a time finds none of the faults of depth 3 and 4** | 0 |
| 2. Settings | each of the four has used its 4 dollars or found nothing better in two tries | 16 |
| 3. Not impossible | the model gets each fault of lot 102 among only twelve entries and finds at least 90 of 100 at every depth. So it understands the task, and what it misses later it misses because it does not find the entries | 1 |
| 4. Neither too easy nor impossible | with all 2500 entries of lot 102 the yardstick finds at least 80 of 100 faults of depth 1, and between 20 and 85 of 100 of depths 3 and 4 together | 9 |
| 5. One change | if step 3 or 4 fails, the wording, the size or the share of deep faults may be changed once, and steps 3 and 4 are done again | 9 |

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

| one lot, both sizes, dollars | model alone | notes | guard | Python | rules |
|---|---|---|---|---|---|
| writing or sorting | - | 2.5 | - | 8.0 | 5.8 |
| looking for faults, links followed | 3.5 | 5.2 | 0.6 | - | - |
| 48 failures | 1.9 | 2.0 | - | 0.2 | 0.2 |
| eight new entries, at both sizes | 0 | 0.8 | - | 0.2 | 0.2 |
| **together** | 5.4 | 10.5 | 0.6 | 8.4 | 6.2 |

A lot costs about 31 dollars, three lots about 93; the counted runs stop at 100. With the gate (at most 35) and one judge (at most 5) that makes at most 140. Python and rules write each entry once, and both sizes use it. How much
following links costs is a guess; the gate will show it. If the gate shows that three lots do not fit into 100 dollars, the number of entries is lowered before the first counted run, not the number of lots.

The model alone does not check new entries: without keeping anything it would have to read everything again each time.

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

## What is built, and what step 1 of the gate showed

Built and tested: the drawing of stations, entries, faults and failures, the simulation's measurements with noise, two truth programs, both written forms, the checker, the deciding in Python and in the rule engine, the notes with their look-ups, the judging of
alarms, `count.py`, and the program for step 1 of the gate (`gate_programs.py`, results in the folder [gate](gate)). **Not built yet:** the prompts and the program that calls the language model.

**Step 1 is passed, on the two practice lots and also on the three lots that will count.** No language model was called, so this says nothing yet about any solution.

| checked | practice lots 101 and 102 | counted lots 1, 2 and 3 |
|---|---|---|
| facts that agree with the simulation, of ten tries with noise | 80 of 80 facts, 10 of 10 tries each | 120 of 120 facts, 10 of 10 tries each |
| both truth programs find exactly the 32 planted faults, at both sizes | yes | yes |
| both find what each of the eight new entries brings | 16 of 16 | 24 of 24 |
| both decide the 48 failures the same way, at both sizes | 96 of 96 | 144 of 144 |
| checker, entries written by a program as Python, 2500 entries | all faults, nothing else, 3.1 s | all faults, nothing else, at most 3.0 s |
| checker, entries written by a program as rules, 2500 entries | all faults, nothing else, at most 1.9 s | all faults, nothing else, at most 2.0 s |
| longest check of one new entry against 2500, without the language model | 1.2 s | 1.5 s |

In lot 3 the check first reported a difference for two failures. Both programs gave the same answer; for each there are two equally short reasons, and the program named the other one. The check now compares the answer and the number of entries needed, which is all that is used.

- **Named conclusions work in the rule engine as it is,** when each named conclusion and each plan has a small tree of its own and our program evaluates them one after the other.
- **The links between stations are followed by our program, not by the rule engine,** in Python and in the rules alike. So the test shows what a formal form with a checker can do; it does not show that EQL follows links.

### Against rules: where the engine fails today

Whoever writes rules without knowing these limits gets wrong answers. The first two raise no error, so nobody notices. This test avoids all three; the engine was not changed. The smallest program for each stands in [engine_limits](engine_limits) and prints what comes out and what should.

| what fails | what comes out | program |
|---|---|---|
| a rule tree with a condition that asks another rule tree | **silently** no conclusion. The engine forgets the outer evaluation after the inner one; a repair would take about three lines and a test | `nested_rule_trees.py` |
| what one query concludes as the domain of another query with a condition | **silently** no result, and the first query has none afterwards either. With the list of its results it is right. The cause is not known | `query_as_domain.py` |
| one tree with many alternatives in a row | 190 rules work, 195 end in a `RecursionError` | `many_alternatives.py` |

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
