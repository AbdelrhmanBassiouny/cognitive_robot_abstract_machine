# The long experiment, planned before its first counted run

Three parts. Nothing here has been run except two small checks for room (`README.md` and `second_check/README.md`).

## What holds for every part

- **Who decides.** The benchmark's own check, or for planning the simulator with that check. No method ever sees it, its verdicts, or
  how an end state was made. No language model labels anything.
- **What a method knows.** The same for all: the order, the kitchen at the start, and the same list of facts about a kitchen
  (`situation.py`). Python and EQL get the same named relations (touches, is inside, gap between, is open by ...), so the
  language of the goal is the only difference.
- **Same model, same effort, same budget.** At most the same number of questions, repair rounds and written tokens for each task. The manual a language needs is not taken off its budget, but reported as its price (about 4 000 tokens read for EQL). What a
  method does not use is reported, not given to another. Questions, practice kitchens, examples and repairs are part of the budget, so every method that can use them gets them.
- **Tuning.** Every form gets the same number of tuning rounds on the 20 tuning tasks, by the same written procedure, and its prompt is
  then frozen by a commit before the counted tasks are touched. The 20 tuning tasks are drawn by lot from the tasks not used so far. The ten tasks of the first check for room, picked by hand, only serve to build the programs. None of these 30 is ever counted.
- **Repeats.** Three for every goal and plan a language model writes. Judging a single end state is done once, because its chance errors average out over 14 states; on 20 tasks it is done three times to show the spread. Rates are first averaged within a task, then over tasks. Ranges come from
  redrawing tasks, 10 000 times.
- **What is saved.** Code version, the whole model of the kitchen, seed (the seed alone is not enough: the benchmark now and then draws other objects from the same seed, so a reopened kitchen is compared with the record first), prompt, raw answer, tokens, seconds; for every end state the joint positions, the facts, the
  check's verdict; for every robot run the joint positions 25 times a second, sensor values, and which goal was active when; for every decision its time, what the method saw, what it chose and why, the written goal, its reading in plain words, and the questions with their answers. One program
  computes all numbers from these files.
- **The plan is frozen in a form a program can check.** Before the first counted run, `plan.yaml` (question, what refutes each hypothesis, main measure, number of cases, stopping rule, rule for the scenes with its seed) is committed and pushed, and the checking program for experiment rules is run on it. The check for room was run before that program existed and does not follow its format.
- **Scenes for the video.** Three scenes, fixed before the runs by a rule and its seed (20261226): a typical success, a typical failure from another task, and a case on which the methods differ. Within each group the case is the one with the smallest hash of seed, group and case. If a group is empty, the video says so.

## Which tasks

Task classes whose check reads only the present state, that open here, and for which a recipe of putting things and moving doors reaches
an end state the check accepts. Of the 314 task classes that qualify by the first two tests, tasks are drawn by lot until 20 for tuning, 80 to be counted and 30 in reserve have a check that fits its instruction. Tasks drawn that have no working recipe after one hour are replaced by the next in the lot, and listed.

Before counting, every drawn check is read beside its instruction with the definitions of `audit.md`, twice: the second reader is fresh and does not see the first reading. How often the two agree is reported. Where they disagree, an end state made in the simulator decides if one can show the fault; otherwise the task is put apart, not counted. The tasks fall into two groups that
are **reported apart**: those whose check fits the instruction, and those whose check is wrong, incomplete or stricter. A method that rejects what a wrong check accepts is not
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
   One change for each task, drawn by lot from those that turn at least two verdicts, shared out evenly.
   The kinds are always shown apart, because they differ in how lifelike they are: "one part does not matter" often makes a person who is content with half of the order, and "nothing on the floor" is something a model expects anyway.
   The main result leaves the first of these out. The fourth kind is new and **has not been tried**; it gets its own check for room on the 20 tuning tasks before anything is counted. The order does not mention it: only asking can reveal it.
4. **Very hard: two such changes at once.** Three questions can then not settle everything.

Steps 3 and 4 are also what guards against tasks a model has seen in training: the changed check is nowhere on the internet. For each task the model is asked beforehand to write the
published check from the class name alone; tasks where it does so with the right numbers are marked, and all results are also given without them.

## First of all: is there room?

**Done on 25 December 2026, and passed** (`second_check/README.md`): 16 points and errors on 14 of 20 tasks. Two things it showed matter for this plan: E? and P? erred equally often (0.9 points apart, range -0.6 to 2.9), and MP? and ME? did *worse* than A?, L?, P? and E? by 9 to 12 points, because the meanings the model lists are too strict. And only about 7 of the 16 points come from the hidden wish; the rest is there with the published check too, which the yardstick knows and no method does. What follows is the text as it was before that check.

The check for room did not show it for the main result: without "one part does not matter", methods with questions erred in 10 %, all from one task of five. So before anything is counted, the 20 tuning tasks, drawn by lot, are run at steps 2 and 3 with A?, L?, P?, E?, MP?, ME?, MP?? and ME??, with scored and askable end states kept apart.
**Counting starts only if** at step 3, without "one part does not matter", the better of A? and P? makes at least 10 points more errors than the program that knows the rules with the same answers, and errs at all on at least 7 of the 20 tasks.
The rule looks at A? and P? only, so that a new method cannot change whether it is passed. The fourth kind of hidden wish, a free choice settled, is tried here too, and each kind is reported apart.

**Cost of this check**, estimated: 25 million tokens read, 4 million written, one model at medium effort. Not included: writing 20 recipes and the EQL form, which nobody has measured. `plan.yaml` is committed and pushed before its first run.

| what | calls | tokens read |
| --- | --- | --- |
| A? and L? judge 14 end states of 20 tasks, at step 2, step 3 and with a free choice settled | 1 700 | 11 million |
| P? and E?, 3 repeats, 2 calls each | 720 | 6 million |
| the meanings of MP and ME, 3 repeats, one repair | 240 | 2 million |
| shared questions | 180 | 2 million |
| controls told the hidden check, second reading of the checks, spare | | 4 million |

If the check is not passed, step 4 is tried on the same tasks by the same rule. If that fails too, hypotheses 2 and 3 are not run, the lack of room is the result, and the user decides whether hypothesis 1 is worth running alone.

## Part one: judging end states

**Question.** Which way of writing a goal tells a kitchen that is as the person wanted from one that is not?

**End states.** Made by physics from each task's recipe by the same rules for all tasks (`recipes.py`): all steps; all but one step; a thing beside its target; upside down; on the floor; both in one place; a door open by 3, 40 and 80 %; the
target itself moved; a bystander knocked over. Near the line the hidden check draws, two more on either side of it. About 14 scored ones for each task and kitchen.
The check labels them, whatever they were made for.

**End states that hang on a number nobody was told.** "Next to" is 15 cm in one check and "fully open" is 70 % in another. Without asking, a method meets such a number only by luck. A program finds these end states: it halves and doubles each number of the hidden check, and marks every end state whose verdict turns.
They are scored apart from the main result. They are fair only to methods that may ask, and only where an answer can reveal the number. So at step 3 a change is only drawn if at least one kitchen that can be asked about gets another verdict through it.

**Which are scored and which can be asked about.** Kitchens made the same way in two houses nearly always get the same verdict (120 of 129 in the check for room), so an answer about one would give the other away. For each task the ways of making end states are therefore split by lot into two halves:
one half can be asked about, in another house; only the other half is scored, for every method alike. Ways that carry out the very same steps, such as "all steps" and "all steps, drawn again", always go into the same half. That needs about 28 ways for each task. A task counts only if at least three scored end states are accepted and three refused.

**Methods.**

| | no questions | up to three questions |
| --- | --- | --- |
| no written goal: the model judges each end state | A | A? |
| a rule in plain words, written beforehand, by which the model then judges | W | W? |
| a check in Python | P | P? |
| a condition in EQL | E | E? |

Four more methods join them, all with questions. In the check for room the answers would have allowed 2 % errors, but 16 and 19 % were reached: the model hears the answers and does not use them well. These methods ask whether a program uses them better.

| | who writes the possible meanings | who strikes them out and decides |
| --- | --- | --- |
| L? | the model lists 10 to 30 possible meanings of the order in words | the model strikes out what an answer contradicts, then judges |
| MP? | the model writes 10 to 30 checks in Python | a program |
| ME? | the same in EQL | a program |
| MP?? and ME?? | the same meanings as MP? and ME? | a program, which also chooses the questions |

- **How the program works.** The model writes the meanings before any question, from the order and the start alone: other numbers, parts that may not matter, extra wishes, free choices. The program strikes out every meaning that contradicts an answer. If none is left, it keeps those that contradict the fewest. It decides each kitchen by the majority of the meanings left; a tie is "not done".
  In MP?? and ME?? it asks next about the practice kitchen that divides the meanings left most evenly.
- **What is compared.** L? against A? shows whether listing helps, MP? against L? whether the program helps, ME? against MP? whether EQL helps, and MP?? against MP? whether better questions help. All but the last use the same shared questions.
- **Kept fair.** The model is not told by which rules the hidden checks were changed; only the yardstick knows them. All four may write the same number of tokens and meanings.
- **W is there to tell "writing it down" from "a formal language".** If W? does as well as P? and E?, writing down is the finding.
- **Reading back is given to W, P and E alike.** Following CycleSQL (arXiv 2411.02948), where turning a query back into words alone was unreliable, the method sees its goal in plain words together with two practice kitchens the goal accepts and two it refuses, without the person's opinion, and may correct the goal once.
  A has no written goal that could pick kitchens; it gets four drawn by lot, also without an opinion, and may note down once what it will look for. EQL's sentence is made by a program from the condition, which is its real advantage: it cannot flatter the condition. For Python the model that explains sees only the code, not the order. P and E are also run without reading back.
- **The plain sentence**, "First say what you are unsure about", is tried with A, P and E, as it is, and in a second wording fixed beforehand that adds "then decide as this person most likely would".
- **The same practice kitchens without answers** (A0, P0, E0): a control. If seeing them helps as much as the answers do, then variety is the finding, not asking.
- **A told, P told, E told**: given the hidden check. They only test whether the facts are enough. They are no yardstick, because they know what the others were never told.
- **What the answers allow**: a program that knows the published check and the rules of the changes, but not which change was drawn, and hears the same answers (`reachable.py`). This is the yardstick for every method that asks; without answers it is the yardstick for those that do not.
- **Same help for Python and EQL.** The same named relations, fixed before the counted tasks are drawn and with no numbers built in; the same number of examples with the same content; one repair if the goal does not run.

**Questions.** A question is a kitchen: "would this one be right?" This is how TiCoder (arXiv 2404.10100) asks about code with tests, and it needs no language model to play the person.
**In the main comparison the questions are the same for every form.** The model picks up to three of 12 practice kitchens, one after the other, before any goal is written, and the hidden check answers yes or no. So only the way of writing the goal differs.
A second way to pick, on 40 tasks and never in the main result, lets a program choose the kitchen on which three goals written by the same method disagree most. That is where a written goal could have an advantage of its own.
Free questions in words, answered by a second language model that reads the hidden check, are a side experiment on 20 tasks, with every answer checked by a person.

**Main measure.** The balanced error: the mean of the share wrongly accepted and the share wrongly refused. Always shown beside it: how often a method accepts a mishap, because in the check for room questions taught the methods to accept what the hidden check lets pass. Also reported: both shares alone, every step alone,
questions used, tokens, seconds, the share of tasks with no error at all, and how the error falls with the number of questions (0, 1, 2, 3).

**When two methods count as equal.** Fixed now: a difference below 5 points does not matter. Each comparison ends in one of four ways: the first is better; the second is better (in both cases the range excludes 0); **equal** (the whole range lies within 5 points of 0); or **undecided**. Undecided is never reported as equal.
The ranges are widened for four planned comparisons (Holm's method).

**Hypotheses, and what refutes them.** Steps 2 and 3 together, unless said otherwise.

1. *Asking lowers the error even where nothing was hidden on purpose*: A? against A, at step 2 alone. Refuted if A is better or both are equal. At step 3 asking has to help, because nothing else can reveal the change; there we only report how much.
2. *EQL beats a Python check with the same questions and the same reading back*: E? against P?. **Refuted if Python is better or both are equal. Then asking, or reading back, is the finding for this question.** EQL has lost only if Python is as good on the second question below too. If undecided, we say so.
3. *A written goal beats judging each kitchen*: P? against A?, and W? against A? as a second look. Refuted if A? is better or both are equal.
4. *The plain sentence makes the questions unnecessary*: A with the sentence against A?. Refuted if A? is better.

**Size.** 80 tasks whose check fits its instruction, at steps 2 and 3. About one check in three is faulty, so about 125 have to be drawn and read to find 80; the faulty ones that turn up are run on 20 tasks and reported apart. At step 3 the 80 tasks get one of three kinds of change; "one part does not matter" is run on 20 of them in addition.
In the check for room the difference between two methods on the same task had a standard deviation of 7 to 16 points, and 8 between the two forms with questions. The smallest true difference found with a chance of 80 % is then 3 to 6 points (3.3 × deviation ÷ √80, which allows for four comparisons).
"Equal" can be shown if the deviation is about 10 points or less. The check for room had ten tasks with one kitchen each, so all this is rough. It is computed again after the 20 tuning tasks; if 80 are too few, 30 more tasks are added before counting starts, never afterwards.

**Stopping rule.** All tasks are run, and nobody looks at a comparison before. An answer that cannot be used, after the one repair every form gets, counts as wrong. If a step turns out too easy, it stays in and is reported as too easy; whether steps are too easy is decided on the tuning tasks. The run stops early only for a fault of our own programs, never of a method's answers;
then the fault is written down and every method is run again.

## The second main question of part one: what can be shown before the robot acts?

Added on 24 December 2026 at the user's wish. Not part of the first two small checks, which count errors alone. **On 25 December 2026 the user asked for a small test of this question first**: [`trust_test/`](trust_test/) says what works today without a language model and holds the plan of the rest. What it finds may change this section.

**Why it weighs as much as the first.** Two ways of writing a goal may make equally few errors, and still differ in what anybody can find out about the goal before the robot moves. Knowledge in plain notes cannot be asked about by a program, and nothing prevents contradictions in it. Whether a formal goal really is better here is measured, not assumed.

**Who takes part.** A, W, P and E, all with questions, on the same goals they wrote for the first question. Each gets the best tool that exists for its form, and the same time and tokens. For A and W, the notes or the rule, that is a language model. For P it is what can be done with Python: running it on many kitchens, searching for a counterexample by a program (such as CrossHair or Hypothesis), and reading the syntax tree. For E it is running it, reading the condition's own structure, and a translation to a solver where one exists.

| question about the goal | how the right answer is known beforehand | what counts |
| --- | --- | --- |
| Does it contradict itself? | half of the goals get a planted contradiction, by a program for P and E and by the same change in words for A and W; every planted one is shown to be unsatisfiable by going through all kitchens of a small world | planted ones found, false alarms |
| Does it contradict a standing demand, such as "nothing hot next to a child's cup"? | the same, with ten standing demands fixed beforehand | the same |
| Can it be reached at all? | the search of part two, on kitchens small enough to try everything | right answers |
| Does it allow a kitchen a safety demand forbids? | all kitchens of the small world | right answers; and whether the answer holds for *all* kitchens or only for *tried* ones, which is reported apart |
| Does the same kitchen always get the same verdict? | each kitchen is judged five times | share with one verdict |
| Does the reading in plain words say the same as the goal? | pairs of kitchens on which a slightly wrong reading differs from the goal | wrong readings found, false alarms |
| On which things and places does it depend? | change one thing at a time and see whether the verdict of the goal can turn | things missed, things named wrongly |
| Which demand refused this kitchen? | goals built from known demands, of which exactly one fails | right answers |

**Main measure.** The share of the eight questions answered rightly, false alarms counted as wrong; every question is also shown alone. "Cannot be answered with this form" counts as not answered rightly, and is shown apart from wrong answers.

**What refutes what.** *A formal goal can be checked better than notes*: E and P against W. Refuted if W is as good, within 5 points. *EQL can be checked better than Python*: E against P. Refuted if Python is as good. **So EQL has lost only if Python is as good on both main questions**, and a written goal is not worth it only if judging without one is as good on both.

**Open.** The small world has to be large enough to be like a kitchen and small enough to go through completely; that is tried on the 20 tuning tasks first. The cost is not in the table below.

## A side part: finding checks that are already wrong

The faulty checks are not only a nuisance. They are this experiment's question found in the wild: somebody wrote down a goal, and it does not say what was meant.

**Question.** Shown an instruction and the check that exists for it, which way of writing a goal finds out that the two do not fit?

**Cases.** All checks both readers agree on, faulty and fitting ones mixed, in the proportion they have in the lot, so that false alarms count too. Those that accept too much and those that refuse too much are reported apart. A fault counts as true only if an end state in the simulator shows it.
**Methods.** The model reads the check and judges it (the simplest way); the same with the plain sentence; the check is explained in plain words by a model that does not see the instruction, and then compared; the goal is written anew from the instruction alone, in Python or in EQL, both are run on the same end states, and where they disagree the model says who is right.
**Measured.** Faults found, false alarms, and whether the end state that is shown really proves the fault. **Refuted**, for each written form, if simply reading the check finds as many faults with no more false alarms. **Size.** With about 200 checks read, some 70 faulty ones are expected, but the audit's range allows 36 to 113. Three repeats. It needs no new end states beyond those of part one, so only tasks with a recipe can be used; how many faults can be shown there is not known yet.

## Part two: planning

**Question.** Which way from an order to steps leaves the kitchen as the person wanted?

**Methods.**

- **S**: the model writes the steps, and may look at them once more and correct them. That shows what the checking program itself is worth.
- **S+check**: a program checks the steps, says which step fails and why, and the model tries again.
- **E+plan**: the model writes an EQL goal, a planner finds the steps.
- **PDDL+FD**: the model writes the goal in PDDL, the usual planning language, and Fast Downward finds the steps. As in LLM+P (arXiv 2304.11477), it gets the domain file and one worked example; so does EQL.
- **S?+check, E?+plan and PDDL?+FD**: the same, plus the same three answered questions.
- **Reading back is given to all of them, with and without questions**, except S: the method sees the kitchen its plan would lead to, in plain words, and may correct its steps or its goal once. So a method and its version with questions differ in the questions alone. On the 20 tuning tasks each is also run without reading back, to see what that is worth.

**The same for all.** Up to five repairs with a reason: a step that is not possible, a goal that does not run, or a goal no plan reaches. The kitchen's actions (go, take, put, open, shut, turn a knob) are written once and translated by a program into EQL actions, PDDL and the list of steps the model reads. A test checks on 500 random steps that all three allow and change the same things.
**The spots are the same too**: before planning, a program draws 20 free spots for each surface and works out for each what is near it, in words and in numbers. All methods choose among these spots, so none can fail only because its language has no word for "within 15 cm". The start facts come from the simulator for all, because what is asked here is the goal, not the start.

**Carrying it out.** Steps are carried out in the same simulator by the program of part one that puts things and moves doors, with a drawn error of place (standard deviation 1 cm). One step in twenty fails, drawn by lot beforehand and the same for all methods. After every step the program compares the kitchen with what was expected; if they differ, it repeats the step once, and then asks the method
for a new plan from there, at most twice. A real grasp is not simulated: a robot that drops things would hide the difference that is asked about. The hidden check decides.

**Difficulty.** Number of steps needed: 2 to 8, 9 to 14, 15 and more (a shut door in the way, a place that must be emptied first, two orders in one). Crossed with steps 1 to 3 of the wording. The ten recipes so far need three moves at most, so it has to be shown first that enough long tasks can be made.

**Main measure.** Share of tasks the hidden check accepts at the end, wording steps 2 and 3. Each failure is put into one of four classes by a program: wrong goal (the plan reaches its own goal, the check says no), no plan, a step that is not possible, failed while carrying out.

**Hypotheses, and what refutes them.** Same four outcomes as in part one; here 10 points count as a difference that matters.

1. *With 9 and more steps, a planner beats steps written by the model with a checking program*: E?+plan against S?+check. Refuted if S?+check is better or both are equal.
2. *Questions help planners more than they help written steps*: the gain of E?+plan over E+plan against the gain of S?+check over S+check, all with reading back. Refuted if the second gain is larger or both are equal.
3. *EQL and PDDL are equal*, which is what we expect. Refuted if one is better.

**The smallest sound EQL planner.** `krrood.planning` already has states, actions with preconditions and effects, and the query for all applicable actions. What is missing is the search. `smallest_planner.py` adds it in about 40 lines: breadth first, a set of states seen, the goal evaluated in each.
It is sound, because each state comes from applying an action whose precondition held and the goal is evaluated by EQL itself; it finds a shortest plan, and says there is none if the states run out. Tried here (`python smallest_planner.py <things> <places> <things to store>`): storing 3 things in a shut cabinet, 8 steps, took 0.4 s. It does not scale: with 5 things and 3 places a six-step plan took
12 s, with 8 things and 4 places it found nothing in 45 s. One trap: EQL looks at every object that exists in the running program, so things left over from an earlier problem join the next one. Each problem needs a process of its own. So part two needs one step more, which is the item `compiled-search-ff` of the plan `eql-planning`: ground the actions through EQL once, search on numbers, use the heuristic of FF. Until that exists, the EQL condition is translated to PDDL and solved by Fast Downward
(plan item `unified-planning-backend`), and each plan is then replayed through EQL, which keeps it sound. In that case E+plan and PDDL+FD use the same search and differ only in how the goal is written, which is the cleaner comparison.

**Size.** 80 tasks: 20 with 2 to 8 steps, 60 with 9 and more. 3 wordings, 3 repeats, 7 methods: 5040 plans, of which about 2500 differ and are carried out. We have not measured how much success differs from task to task. If its deviation is 40 points, 60 tasks show a difference of 17 points or more, so part two finds only large differences, and "equal within 10 points" will probably stay undecided.
The 20 tuning tasks tell; the size is then fixed again before counting. **Stopping rule**: as in part one. If the tuning tasks show that S alone reaches 90 % with 9 and more steps, longer tasks are made before counting starts.

## Part three: code contracts, a sketch

**Question.** Does a stated contract, what must hold before and after a function, reject wrong programs and accept right ones?

Take 40 functions of public libraries with thorough tests. Wrong programs are made by a mutation program, right ones are the function itself and rewrites that pass all tests; the hidden tests decide. The contract is written from the docstring alone, as a Python postcondition, as an EQL condition read back, or not at all (the model reviews the code). Measured: wrong programs accepted, right programs
rejected. Refuted if a plain review by the model does as well. The nearest work known to us is on postconditions written by language models; it must be read before this sketch becomes a plan.

## What part one is known to need before it starts

1. The EQL form does not exist yet: the named relations with their own words for reading back, and a program that runs an EQL condition on the saved facts. It has not been tried, so nothing here says how well it does.
2. A room check of the fourth kind of hidden wish.
3. Recipes for about 120 more tasks, and about 28 ways of making end states for each, twice as many as now. For the ten so far, two needed a second or third attempt.

## Cost

The four methods that work with many possible meanings were added later and are **not in this table**; their cost is computed from the check for room on the 20 tuning tasks, before the plan is frozen.

Computed from what the check for room really used: judging one end state read 3 400 tokens and wrote 430, and read 6 800 once answers were part of the text; writing one Python check read 2 800 and wrote 1 080, and read 5 900 with answers; picking one question read 12 000 and wrote 670. About half of the calls carry answers or practice kitchens. EQL needs its manual in the prompt, taken here as 4 000 tokens more for the EQL ways. "Hours" are for eight questions or three simulators at once.

| what | how many | tokens read | tokens written | hours |
| --- | --- | --- | --- | --- |
| part one, judging: 8 ways, 14 end states of one kitchen, steps 2 and 3 on 80 tasks, 1 and 4 on 40 | 27 000 | 138 million | 12 million | 4 |
| part one, written goals: 18 ways, the same tasks and steps, 3 repeats, 2 calls each | 25 900 | 159 million | 28 million | 7 |
| part one, questions: the shared ones, and the second way to pick on 40 tasks | 2 200 | 15 million | 2 million | 1 |
| part one, end states of 80 tasks in 3 kitchens, their practice kitchens and changed checks | 480 kitchens | | | 8 |
| part two, plans, about 4 calls each | 20 200 | 134 million | 21 million | 7 |
| part two, carrying plans out, about 30 seconds each | 2 500 | | | 7 |
| **both parts** | | **about 445 million** | **about 63 million** | **about 34** |

Most of what is read is the same text again and again, which a provider charges less for. Not included: writing about 120 more recipes and reading about 200 checks beside their instructions, twice, which nobody has measured yet; the runs that are reported apart (faulty checks, "one part does not matter"), about a tenth more; and part three.
**A smaller version** of part one, steps 2 and 3 only, without the controls, the second wording and the second way to pick, costs about 115 million tokens read and 13 million written, and still answers its four hypotheses.

**Order.** Part one first. Part two starts only once part one shows how much questions help and which form loses, because its goal forms are taken from there.
