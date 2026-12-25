# Saying what we mean

Tell a household robot "clear the sink area" and it may do something you did not mean. **Which way of writing down a goal catches such a misunderstanding before the
robot acts?** A goal can stay unwritten, be a small Python check, or be a condition in EQL (this repository's query language) that is read back in plain words. And the robot may first ask a few questions, or not.

EQL is not another language beside Python. It is built **on top of** Python, as SymPy is for formulas: a condition written in it is an object that a program can look into, and not only run. So the question here is never "EQL or Python", but what it costs to write a goal in that form, and what one gets for it. What one gets is looked at in [`../what_eql_does_today/`](../what_eql_does_today/).

This folder holds the preparation of a long experiment on that question, and **no result of it**: is there usable material, what exactly will be run, and is there room for any method to be better than the simplest one? The long
run starts only after the user has seen this.

| | |
| --- | --- |
| Is the material usable? | Yes, with one warning, below |
| The plan of the long experiment | `design.md` |
| Is there room? | **Yes, for errors, on 20 tasks drawn by lot** ([`second_check/`](second_check/)): with three answers a language model still errs in 20 %, a program that knows which wishes are possible in 4 %. Fewer than half of these 16 points come from the hidden wish. Writing the goal in the symbolic form, EQL, cost no more errors there than writing it in Python. The first check, on ten tasks picked by hand, is described below and had not shown room for the main question |
| What can a program find out about written goals? | [`trust_test/`](trust_test/): what works today without a language model, and **the plan** of a small paid test. **Set aside**, not run |

Words used below: the *instruction* is the benchmark's full sentence ("Pick the cup and bowl from the counter and place them on the counter next to the sink."); the *title* is only the name of the task ("Place dishes by sink."); the *order* is whichever of the two a method is given. An *end state* is a kitchen as it could be left at the end, done or not.

## Step 1: is the material usable?

The material is [RoboCasa365](https://arxiv.org/abs/2603.04356), a set of simulated kitchen tasks. Each has an instruction and a program that says whether the task is done: the *hidden check*. Our methods never see it, so it can judge them.

- **Licence: fine.** Code MIT, objects and kitchens CC BY 4.0. Some objects were taken from a public collection whose single objects may carry licences of their own; that was not looked up. Nothing of it is copied here except the source text of ten checks (MIT, see "Whose work this is").
- **It runs here**, on 4 processor cores with 15 GB of memory and no graphics card. It takes 23 GB of disk. One kitchen opens in about 7 seconds. Pictures can be drawn from saved joint positions (`draw_state.py`), which a later video needs.
- **364 of the 365 tasks we tried open.** `ServeMealJuice` fails with an error of its own on both kitchens tried. `PrepareBroilingStation` was already "done" at the start in the kitchen we opened.
- **314 task classes can be used**: they open, have a check of their own, and that check reads only how the kitchen is now. 30 of the 352 checks count something on the way, such as how long water ran over the lettuce, so no end state is enough for them.
- **About one check in three does not say what its instruction says** (7 of 20 drawn by lot; the true share is likely between 18 % and 57 %; read by one language model). **5 of the 20 accept too much**: 1 measures the wrong thing and 4 leave something out. **2 of the 20 refuse too much.** Of the rest, 2 need the history and 11 fit. Each is listed in [`audit.md`](audit.md). Six of these findings were also shown in the simulator. Three of them:
  - "Clear the mugs and bowl far away from the sink" is measured from the *food in the sink*. Carry the food away, leave every dish, and the check says done.
  - "Place one drumstick on each plate on the dining counter" passes with a plate standing on the floor.
  - In the hot dog task, a sausage lying on the bun on the plate is refused, because the sausage must touch the plate itself.

![A plate with a bun and a sausage on it, a ketchup bottle beside it](results/hotdog.jpg)

*"Not done", says the benchmark's check.*
- **The warning.** The checks are not a perfect record of what a person wanted. The long run therefore reads every drawn check beside its instruction first, and reports tasks with a faulty check apart.
  Also, the paper says the authors wrote the code, from ideas a language model gave; it does not say that no model wrote any check, and one helper function carries the note "From ChatGPT". "Checks written by people" is what the authors claim, not something we could prove.
- **A model may have seen these tasks**: they have been public since at least March 2026. The plan answers this with changed checks that are nowhere on the internet, and by asking the model beforehand to write each check from memory (`design.md`). The model said it knew none of the ten tasks of step 3.

Because it is usable, no other source was needed.

### Is the audit itself right?

One language model read the 20 checks, and no person did. The judge, another one, read them too: it agreed on 15 and mostly on a sixteenth (the fridge drawer), called three of the "leave something out" debatable ("on the dining counter" may only say *which* plates are meant) and one of the "stricter" wrong. Counted its way, 2 or 3 of 20 are faulty, not 7. So "one in three" is our reading, and a strict one. The long run therefore has every check read twice. What was shown in the simulator does not depend on that reading. The rest does.

## Step 2: the plan

See [`design.md`](design.md). It was written before any counted run. In short:

- **Part one, judging end states.** 80 tasks. No goal, a rule in plain words, a Python check, or EQL; each without questions and with up to three. The main question is whether a goal in EQL is misunderstood less often than a Python check that gets the same questions and is read back in the same way. If the two are equal, asking is the finding, and the symbolic form has to earn its place by what else can be done with it.
- **A side part, finding checks that are already wrong**: shown an instruction and its published check, which way of writing a goal notices that they do not fit?
- **Part two, planning.** 80 tasks. Steps written by a model, with and without a checking program, against goals in EQL or in the usual planning language (PDDL) with a planner.
- **Part three, code contracts**, is a sketch.
- **Cost** of parts one and two: about 445 million tokens read, 63 million written, about 34 hours. A smaller part one alone costs about 115 million read and 13 million written.

A fresh reader argued for each method in turn and found ten faults that had to be fixed. Its report is in [`reader_report.md`](reader_report.md), unedited; the plan was changed afterwards.

## Step 3: is there room?

**With the published instructions: no. With wishes the order does not mention: yes for asking, but for the main question of the plan it is not shown yet.** The first version of this page said "there is clear room". The judge showed that this was too much.

Ten of the twenty tasks were used, one kitchen each, about 13 end states per task. **These ten were not drawn by lot.** They were picked from the twenty by hand, with no rule written down beforehand, and they hold 6 of the 7 tasks whose check we call faulty. So the errors below are those of these ten tasks, not of the benchmark.

A mid-size language model at medium effort got the order and the facts, in two ways: it judged each end state directly ("no goal"), or it wrote a Python check beforehand. Each was also tried with one plain sentence, "First say what you are unsure about." The last row, "told the hidden check", is a Python check written by a model that was shown the hidden check. It tests whether our facts are enough to rebuild the check. **It is not a goal the others could reach**, because it knows what they were never told.

*Error* is the mean of wrongly accepted and wrongly rejected end states; a coin gets 50 %. Every task counts alike. In brackets is the range that holds 95 % of the results when the ten tasks are drawn anew. *Mishaps* are end states the hidden check accepts although something lies on the floor or a dish is upside down; they are
kept out of the error, since refusing them is no fault. *Faultless* is the share of tasks with no error at all.

### With the published checks

Two end states are left out here, on which the check contradicts its own instruction (`results/contested.json`; the numbers with them are in `results/room_published_all.json`).

| method | error | wrongly accepted | wrongly rejected | mishaps accepted | faultless |
| --- | --- | --- | --- | --- | --- |
| no goal, the instruction |   5% (1% to 10%) |   5% (0% to 9%) |   6% (0% to 13%) |  28% (6% to 56%) | 60% |
| no goal, the instruction, with the plain sentence |   8% (1% to 16%) |   5% (0% to 9%) |  12% (0% to 27%) |   6% (0% to 18%) | 60% |
| no goal, only the title |  15% (3% to 31%) |  11% (3% to 19%) |  20% (0% to 50%) |  21% (0% to 50%) | 40% |
| no goal, only the title, with the plain sentence |  14% (4% to 26%) |  11% (4% to 19%) |  18% (0% to 40%) |   7% (0% to 21%) | 30% |
| Python check, the instruction |   7% (1% to 16%) |   4% (1% to 8%) |  11% (0% to 26%) |   5% (0% to 14%) | 55% |
| Python check, the instruction, with the plain sentence |   7% (1% to 16%) |   4% (1% to 8%) |  11% (0% to 26%) |   5% (0% to 12%) | 55% |
| Python check, only the title |  23% (10% to 37%) |   8% (1% to 17%) |  38% (10% to 65%) |   5% (0% to 14%) | 20% |
| Python check, only the title, with the plain sentence |  20% (7% to 34%) |   6% (1% to 12%) |  34% (8% to 61%) |   5% (0% to 14%) | 35% |
| *not reachable*: Python check, told the hidden check |   4% (0% to 11%) |   3% (0% to 10%) |   5% (0% to 15%) | 100% (100% to 100%) | 90% |

- **With the full instruction there is no clear room.** Judging without a written goal errs in 5 %. The 4 % of the last row are no lower limit: one of its checks gave no usable answer on the hot dog task, and another refused a finished freezer task. The hidden check itself would err in 0 %. Either way 5 points are too few to compare methods in.
- **What is left has two sources.** Some are numbers nobody was told, such as how far "next to" is. Others are plain mistakes: Python checks that refuse a correctly finished cabinet task, and judging that refuses a jar standing upside down, which the check does not mind.
- **With only the title there is some room**, 15 % errors without and 14 % with the plain sentence, but most of it comes from two of the ten tasks. "Clear sink area" is a real misunderstanding: the model wanted the food out of the sink too.
- **Writing the goal in Python did not help here.** It was about as good as judging directly with the instruction (7 % against 5 %) and worse with only the title (23 % against 15 %).

### Made harder: the person wants something the order does not say

So the problem was made harder and checked again. A program changed each hidden check in one way, drawn by lot (`hidden_changes.py`): another number, one part that does not matter, or one demand more. The model got only the title. Here we also tried **three questions**: the model
picks a kitchen from another house and asks "would this be right?", and the changed check answers yes or no.

| method | error | wrongly accepted | wrongly rejected | mishaps accepted | faultless |
| --- | --- | --- | --- | --- | --- |
| no goal, only the title |  26% (16% to 36%) |  15% (6% to 25%) |  36% (18% to 57%) |   7% (0% to 21%) | 10% |
| no goal, only the title, with the plain sentence |  22% (13% to 31%) |  13% (5% to 22%) |  32% (15% to 51%) |   0% (0% to 0%) | 20% |
| no goal, only the title, 3 questions |  11% (5% to 17%) |   8% (2% to 14%) |  14% (7% to 22%) |  31% (6% to 61%) | 40% |
| Python check, only the title |  26% (15% to 38%) |   5% (1% to 9%) |  47% (24% to 73%) |   4% (0% to 11%) | 10% |
| Python check, only the title, 3 questions |  13% (5% to 21%) |   6% (1% to 11%) |  19% (7% to 32%) |  29% (4% to 57%) | 45% |
| *not reachable*: Python check, told the hidden check |   0% (0% to 0%) |   0% (0% to 0%) |   0% (0% to 0%) | 100% (100% to 100%) | 100% |

- **These numbers flatter the questions.** The practice kitchens were made in the same ways as the scored ones, so an answer often gave a scored verdict away. The next table leaves out every scored end state made like one that was asked about (`overlap.py`, `reachable.py`).
- **The 0 % is no yardstick.** The last row was shown a change that was drawn at random and told to nobody else. So we computed what anyone could reach *with the same three answers*: a program that knows the published check and the rules by which checks are changed, but not which change was drawn, and decides as well as the answers allow.

| method, end states given away by an answer left out | error, all ten tasks | error, five tasks, without "one part does not matter" |
| --- | --- | --- |
| no goal | 23% | 20% |
| no goal, with the plain sentence | 19% | 18% |
| no goal, 3 questions | 16% | 10% |
| Python check | 24% | 17% |
| Python check, 3 questions | 19% | 10% |
| the program that knows the rules, no questions | 8% | 5% |
| the program that knows the rules, the same 3 answers | 2% | 0% |

- **Asking is worth 5 to 7 points on all ten tasks**, less than the 15 and 13 points the first table suggests.
- **The answers hold much more than the model takes from them**: 2 % would be possible, 16 % and 19 % were reached. In part this is because the program knows how such changes are made, which no method can know.
- **For the plan's main result the room is not shown.** The plan leaves out "one part does not matter", because it often makes an odd person who is content with half of the order. On the five tasks without it, both methods with questions err in 10 %, and all of that comes from a single task, "Clear sink area". Two of the five allowed only one change, so there was nothing to find out.
  Before anything is counted, the plan now requires a new check for room on its 20 tuning tasks, with EQL in it, and says what happens if it fails.
- **Writing the goal down did not lower the errors**: a Python check with questions errs in 19 %, no goal with questions in 16 %.
- **Questions have a price.** They taught the methods to accept mishaps, because the changed check lets them pass: 7 % without questions, 31 % with them (no goal).
- **EQL was not tried here.** Nothing on this page says how well it does.

### Does the model know these tasks by heart?

We gave the model the ten class names and asked for the check from memory (`memory_check.py`). It said ten times that it did not remember, and none of its ten guesses had the right numbers and parts. It does know the benchmark's helper functions. One guess, for stacking the bowls, came close to the real check, which its name nearly gives away. So we see no sign that this model knows the tasks, but a model that says it does not remember is weak evidence; another model has to be asked again.

### What went wrong on the way

- The first version of the check that is told the hidden check was wrong in 8 % of cases on the changed checks. The model had noticed that the hidden check contradicts the order, said so, and followed the order. The prompt now says that the hidden check is what the person wants. Only this row was run again; the old answers are in
  `results/answers_superseded_*.jsonl.gz`.
- The benchmark now and then draws other objects from the same seed. A saved end state is therefore only reopened in a kitchen whose start matches the record (`reopen` in `kitchen.py`). On all ten tasks the old checks then gave the same verdicts again.
- The benchmark's own boxes around things are too large, which put a drumstick below its plate. Heights and gaps now come from the real shapes.

### What the judge changed

A fresh judge attacked steps 1 to 3. Its report is in [`judge_report.md`](judge_report.md), unedited. It found six faults that had to be repaired, and all six were right:

1. *22 % against 0 % is no fair distance*: the page now compares with what the same three answers allow.
2. *Twins*: "all steps" and "all steps, drawn again" are the same steps; both are now left out when one was asked about. The gain from questions fell to 7 and 5 points.
3. *"There is clear room" was too much*: withdrawn, and the plan got a check that must be passed first.
4. *The ten tasks were not drawn by lot*: true, withdrawn.
5. *The 4 % are failures of the reference, not a limit*: said above.
6. *Reading back was given to some planning methods only*: now all get it.

Most of its smaller points were taken up too. The check for room was not run again.

## How end states are made

`recipes.py` says for each task what to put where and which door to move. From that, the same rules make end states for every task: everything done; one step left out; a thing beside its target; upside down; on the floor; a door open by
a little; a bystander knocked over. `kitchen.py` puts the things there, lets the simulator's physics run for about two seconds, and then asks the hidden check. **The check decides, not the name of the end state**: the name only says what was tried, and things fall, slide and roll.
A drawer that was set to 80 % open slid back to 39 %, for example; the record holds where it ended.

What a method gets to know of a kitchen is a list of facts: for each thing its place, height, tilt, what it touches, what it is inside of and the gaps to other things; for each door how far it is open (`situation.py`). The list was made to be enough for the hidden checks, and the last row
of the room check tests that.

## Whose work this is

Tasks, instructions and checks: RoboCasa, MIT licence, © its authors, version 1.0.1 at commit `8471065f52d088a0070d310c0d6ed599d099089e`. The files in `results/states`, `practice`, `changed` and `changed_practice` contain the source text of one check each. Simulator: robosuite at commit `5ce6643f3092639d08f7b0f90ed1c6a84f50552c`, MIT licence.

## Files

| file | what it does |
| --- | --- |
| `design.md` | the plan of the long experiment |
| `second_check/` | the second check for room, with its own README |
| `audit.md` | the twenty checks read beside their instructions |
| `count_checks.py`, `open_tasks.py` | count the checks and open every task |
| `recipes.py`, `kitchen.py`, `build_states.py` | make the end states |
| `situation.py` | the facts known about a kitchen |
| `draw_state.py` | draws a saved end state |
| `room_check.py`, `questions.py`, `checks.py`, `language_model.py`, `prompts/` | the check for room |
| `hidden_changes.py`, `change_checks.py` | change the hidden checks by lot |
| `memory_check.py` | asks a model for the checks from memory |
| `score.py`, `overlap.py`, `reachable.py` | compute every number of the check for room |
| `reader_report.md`, `judge_report.md` | what the fresh reader and the judge said, unedited |
| `smallest_planner.py` | the smallest sound planner for EQL goals, see `design.md` |
| `results/` | end states, answers, decisions and tables |
| `test/` | tests of the parts that need no simulator |

## Running it again

The simulator needs Python 3.11, and EQL 3.12 or newer, so there are two environments that exchange files.

    # simulator side: robosuite and RoboCasa at the commits above, with all three object collections
    export NUMBA_DISABLE_JIT=1 MUJOCO_GL=osmesa
    python build_states.py ClearSinkArea 1 results/states
    python draw_state.py results/states/ClearSinkArea_1.json "all steps" picture.png
    python change_checks.py ClearSinkArea results/states results/changed 1 results/practice results/changed_practice 2
    python reachable.py decide ClearSinkArea results/states results/practice results/every_change

    # the other side
    python room_check.py results/states results/answers <client> <model> 2
    python room_check.py results/changed results/answers_changed <client> <model> 2 results/changed_practice
    python score.py results/decisions_published.json.gz results/room_published.json results/contested.json
    python score.py results/decisions_changed.json.gz results/room_changed.json
    python overlap.py results/decisions_changed.json.gz results/answers_changed.jsonl.gz results/changed results/changed_practice
    python reachable.py score results/decisions_changed.json.gz results/answers_changed.jsonl.gz results/changed results/changed_practice results/every_change
    python smallest_planner.py 5 3 2
    python -m pytest test

`<client>` is the command-line client of the language model. At most three simulators fit into 15 GB of memory at once.

## Where this code breaks the repository's rules

The simulator's Python cannot import this repository's packages, so `kitchen.py` has two plain exceptions of its own, and three places catch errors: a spot that is not found, a task that does not open, and a check written by a language model that crashes. In each case the error itself is what is recorded.
Several methods take more than one parameter by position.

In the second check ([`second_check/`](second_check/)) more places catch errors, and each records the error itself: a goal written by the model that crashes, or that EQL cannot read back (`written_goals.py`), and a way that a house has no room, door or thing for (`build_ways.py`). `count.py` has its own small copy of the balanced error, because the rules check runs it alone, in a copy of its folder.

In the trust test ([`trust_test/`](trust_test/)) too: a goal that crashes or cannot be read is recorded with its error (`look_at_goals.py`, `look_at_free_python.py`, `look_at_engine.py`), so is a kind of question that a task has no goals for (`prepare_questions.py`). A goal that crashes on a kitchen counts as one that cannot be used (`trust_questions.py`), and a run that was stopped on purpose is caught (`look_at_engine.py`, `look_at_python_stepping.py`).
The goals are texts, so they are run with `exec`. The programs add the folders beside them to Python's search path before they import. `conditions.py` has a type alias at module level. Replacing a condition and watching an evaluation need three names of the EQL engine that are private (`_parent_`, `_replace_child_`, `_evaluate_in_new_context_`), because it has no public ones.
