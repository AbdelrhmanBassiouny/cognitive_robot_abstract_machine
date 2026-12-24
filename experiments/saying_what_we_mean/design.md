# The long experiment, planned before its first counted run

Three parts. Nothing here has been run except the small check for room (`README.md`).

## What holds for every part

- **Who decides.** The benchmark's own check, or for planning the simulator with that check. No method ever sees it, its verdicts, or
  how an end state was made. No language model labels anything.
- **What a method knows.** The same for all: the order, the kitchen at the start, and the same list of facts about a kitchen
  (`situation.py`). Python and EQL get the same named relations (touches, is inside, gap between, is open by ...), so the
  language of the goal is the only difference.
- **Same model, same effort, same budget.** At most the same number of tokens, questions and repair rounds for each task. What a
  method does not use is reported, not given to another.
- **Tuning.** Every form gets the same number of tuning rounds on the 20 tuning tasks, by the same written procedure, and its prompt is
  then frozen by a commit before the counted tasks are touched. The ten tasks of the check for room are tuning tasks and never counted.
- **Repeats.** Three for everything a language model writes. Rates are first averaged within a task, then over tasks. Ranges come from
  redrawing tasks, 10 000 times.
- **What is saved.** Code version, the whole model of the kitchen, seed (the seed alone is not enough: the benchmark now and then draws other objects from the same seed, so a reopened kitchen is compared with the record first), prompt, raw answer, tokens, seconds; for every end state the joint positions, the facts, the
  check's verdict; for every robot run the joint positions at 20 Hz, sensor values, and which goal was active when. One program
  computes all numbers from these files.
- **Scenes for the video.** Fixed beforehand: for each pair of neighbouring methods in the final order, one task is drawn by lot (seed
  20261226) from those where exactly one of the two was right, and one from those where both were wrong. If there is none, the video says so.

## Which tasks

Task classes whose check reads only the present state, that open here, and for which a recipe of putting things and moving doors reaches
an end state the check accepts. Of the 314 task classes that qualify by the first two tests, 120 are drawn by lot: 20 for tuning, 80 counted, 20 kept
back for a second look after the results are known. Tasks drawn that have no working recipe after one hour are replaced by the next in the lot, and listed.

Before counting, every drawn check is read beside its instruction with the definitions of `audit.md`. The tasks fall into two groups that
are **reported apart**: those whose check fits the instruction, and those whose check is wrong or incomplete. A method that rejects what a wrong check accepts is not
at fault, so the main result uses the first group. Mishaps (a dish upside down, something on the floor) that the check accepts are never counted as
right or wrong; they get their own column.

### Steps from easy to very hard

Each task appears at every step, so steps are compared on the same tasks.

1. **Easy: the instruction as published.** It names every object and place.
2. **Middle: only the title** the authors gave the task, such as "Clear sink area.". Short orders as people give them, and nobody chose the words for this experiment.
3. **Hard: the title, and a person who means something else.** The hidden check is changed by a program: another number (what counts as near, open, far), one part that does not matter,
   or one demand more: nothing on the floor and no dish upside down; what the order does not name stays where it was; every door shut (`hidden_changes.py`).
   or **one free choice settled**: the order leaves something open (which bowl on which plate, how far from the stove, which shelf), and the person cares.
   For this, six different ways of doing each task right are made, and a rule about places and gaps is drawn that some of the six meet and others do not.
   One change for each task, drawn by lot from those that turn at least two verdicts, a quarter of the tasks for each of the four kinds.
   The kinds are always shown apart, because they differ in how lifelike they are: "one part does not matter" often makes a person who is content with half of the order, and "nothing on the floor" is something a model expects anyway.
   The main result leaves the first of these out. The fourth kind is new and **has not been tried**; it gets its own check for room on the ten tuning tasks before anything is counted. The order does not mention it: only asking can reveal it.
4. **Very hard: two such changes at once.** Three questions can then not settle everything.

Steps 3 and 4 are also what guards against tasks a model has seen in training: the changed check is nowhere on the internet. For each task the model is asked beforehand to write the
published check from the class name alone; tasks where it does so with the right numbers are marked, and all results are also given without them.

## Part one: judging end states

**Question.** Which way of writing a goal tells a kitchen that is as the person wanted from one that is not?

**End states.** Made by physics from each task's recipe by the same rules for all tasks (`recipes.py`): all steps; all but one step; a thing beside its target; upside down; on the floor; both in one place; a door open by 3, 40 and 80 %; the
target itself moved; a bystander knocked over. Near the line the hidden check draws, two more on either side of it. About 14 for each task and three kitchens, so 80 tasks give about 3400 end states.
The check labels them, whatever they were made for.

**Methods.** Six, plus rivals and yardsticks:

| | no questions | up to three questions |
| --- | --- | --- |
| no written goal: the model judges each end state | A | A? |
| a check in Python | P | P? |
| a condition in EQL, read back in plain words | E | E? |

- **Each with and without one plain sentence**, "First say what you are unsure about." This is the simplest rival of all.
- **P with read-back** (P+): the Python check gets what EQL gets. Its own words for the check, and the same example kitchens. Without this, a win for EQL could be a win for reading back.
- **Reading back shows a kitchen, not only a sentence.** Following CycleSQL (arXiv 2411.02948), where turning a query back into words alone was unreliable: the method sees the sentence together with
  two practice kitchens its goal accepts and two it rejects, and may correct the goal once. EQL's sentence is made by a program from the condition; Python's by the model.
- **A told** and **P told**: given the hidden check's source. They show how far the facts themselves allow anyone to get: the best possible.

- **The same practice kitchens without answers** (A0, P0+, E0): a control. If seeing them helps as much as the answers do, then variety is the finding, not asking.

**Questions.** A question is a kitchen: "would this one be right?" The method picks up to three, one after the other, from 12 practice kitchens it is shown, and the hidden check answers yes or no.
The practice kitchens are of the same order in another house, so none of them is used for the score.
This is how TiCoder (arXiv 2404.10100) asks about code with tests, and it needs no language model to play the person. Two ways to pick are compared for every form: the model picks, and a program picks the kitchen on which
three separately written goals disagree most.
Free questions in words, answered by a second language model that reads the hidden check, are a side experiment on 20 tasks, with every answer checked by a person; they are never in the main result.

**Main measure.** The balanced error: the mean of the share wrongly accepted and the share wrongly rejected, over tasks whose check fits, steps 2 and 3 together. Also reported: both shares alone, every step alone, questions used, tokens, seconds,
the share of tasks with no error at all, and how the error falls with the number of questions (0, 1, 2, 3).

**Hypotheses, and what refutes them.**

1. *Asking helps more than the form of the goal.* Refuted if the best form without questions has an error no higher than the worst form with three.
2. *EQL read back beats a Python check with the same questions and the same read-back* (E? against P+?). Refuted if the 95 % range of the difference includes 0 or favours Python. **Then asking, or reading back, is the finding, and EQL has lost.**
3. *A written goal beats judging each kitchen.* Refuted if A? is as good as the better of P+? and E?.
4. *The plain sentence does half the work of three questions.* Refuted if it lowers the error by less than half as much. This one could make all the machinery pointless, so it is tested first.

**Size.** 80 tasks at steps 2 and 3. In the check for room, the difference between two methods on the same task had a standard deviation of 8 to 16 points. With 80 tasks, four planned comparisons and a chance of 80 % to find a true difference, the smallest one
that can be found is 3 to 6 points of error (3.3 × deviation ÷ √80). The check for room had ten tasks and one kitchen each, so these deviations are rough. They are computed again after the 20 tuning tasks; if a comparison then needs more than 80 tasks to find 6 points, the 20 tasks kept back are added
before counting starts, never afterwards.

**Stopping rule.** All 80 tasks are run; nobody looks at the comparison before. One exception, decided now: after the first 20 counted tasks, if fewer than 5 % of all decisions of the method without goal and without
questions are wrong at step 2, the step is dropped as too easy, and the tokens go to step 3. If more than one answer in ten is unusable for one form, the run stops, the fault is repaired for all forms, and all are run again.

## Part two: planning

**Question.** Which way from an order to steps leaves the kitchen as the person wanted?

**Methods.**

- **S**: the model writes the steps.
- **S+check**: a program checks the steps, says which step fails and why, and the model tries again, up to five times.
- **E+plan**: the model writes an EQL goal, a planner finds the steps.
- **E?+plan**: the same with reading back and three questions.
- **PDDL+FD**: the model writes the goal in PDDL, the usual planning language, and Fast Downward finds the steps. As in LLM+P (arXiv 2304.11477), it gets the domain file and one worked example.
- **PDDL?+FD** and **S?+check**: the two rivals with the same three questions. Without them only EQL would be allowed to ask, and nothing could be concluded.

The kitchen's actions (go, take, put, open, shut, turn a knob) are written once and translated by a program into EQL actions, PDDL and the list of steps the model reads. A test checks on 500 random steps that all three allow and change the same things. The start facts come from
the simulator for all, because LLM+P's failures came mostly from start facts the model wrote wrongly, and that is not what is asked here.

**Carrying it out.** Steps are carried out in the same simulator by the program of part one that puts things and moves doors, with a drawn error of place (standard deviation 1 cm) and one step in twenty that fails and must be noticed. A real grasp is not
simulated: a robot that drops things would hide the difference that is asked about. The hidden check decides.

**Difficulty.** Number of steps needed: 2 to 4, 5 to 8, 9 to 14, 15 and more (a shut door in the way, a place that must be emptied first). Crossed with steps 1 to 3 of the wording.

**Main measure.** Share of tasks the hidden check accepts at the end, wording steps 2 and 3. Each failure is put into one of four classes by a program: wrong goal (the plan reaches its own goal, the check says no), no plan, a step that is not possible, failed while carrying out.

**Hypotheses, and what refutes them.** *With 9 and more steps, a planner beats steps written by the model with a checking program.* Refuted if the range of the difference includes 0. *Most failures of planners are wrong goals, so questions help them more than they help S+check.* Refuted if
fewer than half of the planner's failures are wrong goals. *EQL and PDDL differ in no way that matters.* This is what we expect from the literature; refuted by a difference of 10 points or more with a range that excludes 0.

**The smallest sound EQL planner.** `krrood.planning` already has states, actions with preconditions and effects, and the query for all applicable actions. What is missing is the search. `smallest_planner.py` adds it in about 40 lines: breadth first, a set of states seen, the goal evaluated in each.
It is sound, because each state comes from applying an action whose precondition held and the goal is evaluated by EQL itself; it finds a shortest plan, and says there is none if the states run out. Tried here: storing 3 things in a shut cabinet, 8 steps, took 0.3 s. It does not scale: with 5 things and 3 places a six-step plan took
14 s, with 8 things and 4 places it found nothing in 45 s. So part two needs one step more, which is the item `compiled-search-ff` of the plan `eql-planning`: ground the actions through EQL once, search on numbers, use the heuristic of FF. Until that exists, the EQL condition is translated to PDDL and solved by Fast Downward
(plan item `unified-planning-backend`), and each plan is then replayed through EQL, which keeps it sound. In that case E+plan and PDDL+FD use the same search and differ only in how the goal is written, which is the cleaner comparison.

**Size.** 60 tasks, 15 for each length, 3 wordings, 3 repeats, 7 methods: 3780 plans, of which about 1900 differ and are carried out. **Stopping rule**: all are run; if after 12 tasks S alone reaches 90 % at 9 steps and more, lengths below 9 are dropped and 15 to 30 steps added.

## Part three: code contracts, a sketch

**Question.** Does a stated contract, what must hold before and after a function, reject wrong programs and accept right ones?

Take 40 functions of public libraries with thorough tests. Wrong programs are made by a mutation program, right ones are the function itself and rewrites that pass all tests; the hidden tests decide. The contract is written from the docstring alone, as a Python postcondition, as an EQL condition read back, or not at all (the model reviews the code). Measured: wrong programs accepted, right programs
rejected. Refuted if a plain review by the model does as well. The nearest work known to us is on postconditions written by language models; it must be read before this sketch becomes a plan.

## What part one is known to need before it starts

1. The EQL form does not exist yet: the named relations with their own words for reading back, and a program that runs an EQL condition on the saved facts. It has not been tried, so nothing here says how well it does.
2. A room check of the fourth kind of hidden wish.
3. Recipes for 110 more tasks. For the ten so far, two needed a second or third attempt.

## Cost

Computed from what the check for room really used: judging one end state read 3 400 tokens and wrote 430; writing one Python check read 2 800 and wrote 1 080; picking one question read 12 000 and wrote 670. EQL needs its manual in the prompt, taken here as 4 000 tokens more. "Hours" are for eight questions or three simulators at once.

| what | how many | tokens read | tokens written | hours |
| --- | --- | --- | --- | --- |
| part one, judging: 5 ways, steps 2 and 3 on 80 tasks, 1 and 4 on 40, 14 end states of one kitchen | 16 800 | 57 million | 7 million | 2.5 |
| part one, written goals: 12 ways, the same tasks and steps, 3 repeats, 2 calls each | 17 280 | 80 million | 19 million | 5 |
| part one, questions: 3 forms, 2 ways to pick, 3 turns, the same tasks and steps | 4 320 | 52 million | 3 million | 1 |
| part one, end states of 80 tasks in 3 kitchens, and their changed checks | 240 kitchens | | | 3 |
| part two, plans, on average 3 calls each | 11 300 | 60 million | 12 million | 4 |
| part two, carrying plans out, about 30 seconds each | 1 900 | | | 5 |
| **both parts** | | **about 250 million** | **about 41 million** | **about 21** |

Most of what is read is the same text again and again, which a provider charges less for. Not included: writing 110 more recipes and reading 120 checks beside their instructions, which nobody has measured yet, and part three. **A half-size version** of part one, steps 2 and 3 only, without the control and with one way to pick questions, costs about 90 million tokens read
and 14 million written, and still answers hypotheses 1 to 4.

**Order.** Part one first. Part two starts only once part one shows how much questions help and which form loses, because its goal forms are taken from there.
