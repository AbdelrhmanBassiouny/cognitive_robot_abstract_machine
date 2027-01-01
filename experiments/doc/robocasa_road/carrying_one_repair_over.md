# Can an agent that may ask the plans carry one repair over to the other places?

**Answer: do not run this trial as it stands.** It is too small and too easy, and the plans cannot yet answer the question that matters. A better question is close by (last section).

- **Too small.** By reading I found six places with the same fault and two arguable ones. Only **two** are confirmed in physics, one of them with a caveat; about six were wanted.
- **Too easy.** Searching the text for two names and following their uses finds seven of the eight. Questions to the plans have almost nothing left to win.
- **The plans do not know it.** Nothing in them says "this move is only there to get clear" or "somebody looked whether there is room". Those two facts are the whole fault.

The list is the answer key. It is kept on its own branch and not described here.

**Confirmed in physics:**

- **The food job**, already named in the last report: the robot lets the food go, then cannot back away by its fixed 20 cm. New: **it runs into the kitchen island**, as in the repaired place. On three seeds it got 10, 13 and 18 cm far. With an early stop counted as done (changed in memory only) the food job succeeded on all three. For this the base was first set back by hand, as in the last report. One of these seeds failed earlier in the job when run again, so a repair needs several checks.
- **A second place**, in a kitchen with 8 cm of room: it fails as it is, and the whole task succeeds when it asks for 3 cm. The caveat: an earlier check for room had to be switched off to reach it.

## What is known

| Work | What it shows | I read |
| --- | --- | --- |
| [Sydit](https://www.cs.utexas.edu/~mckinley/papers/sydit-pldi-2011.pdf) 2011 | One example edit, carried to places a person names: 82 % of 56 | abstract |
| [LASE](https://neverworkintheory.org/2013/09/20/locating-and-applying-systematic-edits.html) 2013 | Finds the places itself, from several examples: 99 % right, 89 % found | a summary |
| [Coccinelle](https://www.usenix.org/system/files/conference/atc18/atc18-lawall.pdf), [Getafix](https://arxiv.org/abs/1902.06111), [CodeQL](https://codeql.github.com/docs/codeql-overview/about-codeql) | One fault becomes a pattern or query that finds others | abstracts, search results |
| [BugStone](https://arxiv.org/abs/2510.14036) 2025 | One repair becomes a rule, a language model checks each place in Linux: 246 of 400 checked were real | abstract |
| [Structural tools, with a placebo](https://arxiv.org/abs/2610.33958) 2026 | Search gives the gain; questions to the code's structure add nothing measurable for 8 of 9 models | main text |
| [RoboDx](https://arxiv.org/abs/2611.23816) 2026 | Robot repairs judged in simulation: 49 of 50 pass, only 17 remove both faults | main text |
| [RoboBugBench](https://arxiv.org/abs/2610.16369) 2026 | 33 real navigation faults judged in physics: 24 to 36 % repaired | abstract |
| [SRTR](https://arxiv.org/abs/1802.01706) 2018, [BETR-XP-LLM](https://arxiv.org/abs/2409.13356) 2024 | Repair or extend one robot program, not its siblings | abstracts |

**Known:** finding the same fault elsewhere from one repair, with or without a language model. **Open, as far as I found:** carrying one repair to sibling *robot plans* and proving each in physics. **We would add** only that proof.

## What the plans can be asked today

- **krrood** (class diagrams, entity query language): which actions exist, their numbers and defaults, who inherits from whom. I asked for every number in these actions: 88 actions, 178 numbers, 49 called a distance. It cannot say which of the 49 are faulty.
- **cramph and coraplex** (a statechart that ran): its steps by type, what ran before what, and why a step failed (`FailureDiagnoser`; read, not tried). It needs a failed run, so it cannot find a fault that still sleeps.
- **Not possible:** a plan's steps before it runs, since most are made when their turn comes. Two of the pick-and-place jobs are not plans as objects at all, only lists of functions.

## The trial, if it is run anyway

| | |
| --- | --- |
| **Same for all** | Model, effort, time and token limit; the repair as a diff, and "find and repair every other place with this fault" |
| **Baseline** | No agent: text search for the names in the repair, and the uses of what it finds |
| **Arm A** | Search, reading, running tests and the simulator |
| **Arm B** | Arm A and the questions above, with a one-page guide |
| **Arm P** | Arm B, but the tools answer about *other* plans. Shows whether the answers help, or only the nudge to look around |
| **Runs** | 5 per arm, 15 in all. Each repaired place: 3 seeds, 3 times each |
| **Measures** | Places found, false alarms, repairs that hold in physics, things newly broken, faults left asleep, tokens and minutes. Scored without seeing the arm; arguable places apart |

**I expect** the baseline to find most places, A nearly all, B no more than A. **The idea is wrong if** B does not find on average two places more than A, with no more false alarms, or if P does as well as B. With so few places there is hardly room for two more.

**Cost.** One check takes about 6 minutes, three at a time on 4 cores. Nine checks for each of six places is about 2 hours per agent run, **about 30 hours of machine time in all**. Agent tokens come on top; I have no measured figure.

**Who could cheat or profit from hints:**

- *History and reports* name places. The agents get a copy without history, reports, record branches or network.
- *The repaired code stands beside another place.* That helps all arms alike; leave it and say so.
- *The guide for B* must not use this fault as its example. A gets a guide of equal length about search.
- *Passing without repairing:* asking for 1 cm everywhere. So the hand must also be clear, and the next job must work.
- *Us:* one reader made the key, partly by text search, which favours A. A second reader should make a list without seeing it.

## Is this the best question?

No. Better ones, best first:

1. **Can the plans say before the run which fixed move will not fit?** Each plan stands in a model of its kitchen, so the room behind the robot can be computed. Text search cannot know it. A rough try over 15 kitchens took about 25 seconds each and pointed me to the one where the second place fails. It was still too generous there: 15 cm instead of 8. Predict for many kitchens which plans will fail, then check in physics. One place times many kitchens gives dozens of cases instead of eight. **One small addition is needed:** a move says what it is for, "get clear" or "be there".
2. **Several kinds of fault at once:** the fixed way back, the fixed recipe, the missing stand. This may give enough places, but text search stays the rival.
3. **The same kind over more repositories.** More places, but each needs plans as objects and a working simulator.

**I recommend the first**, with a small pilot: two jobs, ten kitchens or seeds each, the prediction written down before physics runs. If it does no better than always saying "it fits", stop there.
