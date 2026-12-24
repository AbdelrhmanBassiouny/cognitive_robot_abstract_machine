# Saying what we mean

Tell a household robot "clear the sink area" and it may do something you did not mean. **Which way of writing down a goal catches such a misunderstanding before the
robot acts?** A goal can stay unwritten, be a small Python check, or be a condition in EQL (this repository's query language) that is read back in plain words. And the robot may first ask a few questions, or not.

This folder holds the preparation of a long experiment on that question, and **no result of it**: is there usable material, what exactly will be run, and is there room for any method to be better than the simplest one? The long
run starts only after the user has seen this.

| | |
| --- | --- |
| Is the material usable? | Yes, with one warning, below |
| The plan of the long experiment | `design.md` |
| Is there room? | Yes where the order leaves something unsaid: 22 % errors against 0 %. No where the instruction spells everything out: 5 % against 4 % |

## Step 1: is the material usable?

The material is [RoboCasa365](https://arxiv.org/abs/2603.04356), a set of simulated kitchen tasks. Each has an instruction and a program that says whether the task is done: the *hidden check*. Our methods never see it, so it can judge them.

- **Licence: fine.** Code MIT, objects and kitchens CC BY 4.0. Some objects were taken from a public collection whose single objects may carry licences of their own; that was not looked up. Nothing of it is copied here except the source text of ten checks (MIT, see "Whose work this is").
- **It runs here**, on 4 processor cores with 15 GB of memory and no graphics card. It takes 23 GB of disk. One kitchen opens in about 7 seconds. Pictures can be drawn from saved joint positions (`draw_state.py`), which a later video needs.
- **364 of the 365 tasks we tried open.** `ServeMealJuice` fails with an error of its own on both kitchens tried. `PrepareBroilingStation` was already "done" at the start in the kitchen we opened.
- **314 task classes can be used**: they open, have a check of their own, and that check reads only how the kitchen is now. 30 of the 352 checks count something on the way, such as how long water ran over the lettuce, so no end state is enough for them.
- **About one check in three does not say what its instruction says.** Of 20 drawn by lot, 1 is wrong, 4 leave something out, 2 are stricter, 2 need the history and 11 fit. Each is listed in [`audit.md`](audit.md). Six of these findings were also shown in the simulator. Three of them:
  - "Clear the mugs and bowl far away from the sink" is measured from the *food in the sink*. Carry the food away, leave every dish, and the check says done.
  - "Place one drumstick on each plate on the dining counter" passes with a plate standing on the floor.
  - In the hot dog task, a sausage lying on the bun on the plate is refused, because the sausage must touch the plate itself.

![A plate with a bun and a sausage on it, a ketchup bottle beside it](results/hotdog.jpg)

*"Not done", says the benchmark's check.*
- **The warning.** The checks are not a perfect record of what a person wanted. The long run therefore reads every drawn check beside its instruction first, and reports tasks with a faulty check apart.
  Also, the paper says the authors wrote the code, from ideas a language model gave; it does not say that no model wrote any check, and one helper function carries the note "From ChatGPT". "Checks written by people" is what the authors claim, not something we could prove.
- **A model may have seen these tasks**: they have been public since at least March 2026. The plan answers this with changed checks that are nowhere on the internet, and by asking the model beforehand to write each check from memory (`design.md`). For the ten tasks of step 3 the model did not know them.

Because it is usable, no other source was needed.

### Is the audit itself right?

One language model read the 20 checks, and no person did. What was shown in the simulator does not depend on that reading. The rest does.

## Step 2: the plan

See [`design.md`](design.md). It was written before any counted run. In short:

- **Part one, judging end states.** 80 tasks. No goal, a rule in plain words, a Python check, or EQL; each without questions and with up to three. The main question is whether EQL beats a Python check that gets the same questions and is read back in the same way. If the two are equal, asking is the finding and EQL has lost.
- **Part two, planning.** 80 tasks. Steps written by a model, with and without a checking program, against goals in EQL or in the usual planning language (PDDL) with a planner.
- **Part three, code contracts**, is a sketch.
- **Cost** of parts one and two: about 330 million tokens read, 63 million written, about 34 hours. A smaller part one alone costs about 80 million read and 13 million written.

A fresh reader argued for each method in turn and found ten faults that had to be fixed. Its report is in [`reader_report.md`](reader_report.md), unedited; the plan was changed afterwards.

## Step 3: is there room?

**Yes, where the order leaves something unsaid. No, where the published instruction spells everything out.**

Ten of the twenty tasks were drawn by lot, one kitchen each, about 13 end states per task. A mid-size language model at medium effort got the order and the facts, in two ways: it judged each end state directly ("no goal"), or it wrote a
Python check beforehand. Each was also tried with one plain sentence, "First say what you are unsure about." The last row is the best possible: a Python check written by a model that was shown the hidden check.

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
| **best possible**: Python check, told the hidden check |   4% (0% to 11%) |   3% (0% to 10%) |   5% (0% to 15%) | 100% (100% to 100%) | 90% |

- **With the full instruction there is no clear room**: 5 % error against 4 % for the best possible. What is left is mostly numbers nobody was told, such as how far "next to" is. An experiment on the published instructions alone would show nothing.
- **With only the title there is some room**, 14 % for the simplest method against 4 %, but most of it comes from two of the ten tasks. "Clear sink area" is a real misunderstanding: the model wanted the food out of the sink too.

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
| **best possible**: Python check, told the hidden check |   0% (0% to 0%) |   0% (0% to 0%) |   0% (0% to 0%) | 100% (100% to 100%) | 100% |

- **There is clear room.** The simplest method, no goal and the plain sentence, is wrong in 22 % of cases, the best possible in none.
- **Three questions cut the error from 26 % to 11 % (no goal) and 13 % (Python check), but part of that is a fault of this trial.** The practice kitchens were made in the same ways as the scored ones, so an answer often gave a scored verdict away. Without those end states the errors are 22 % without questions and 13 % with them for no goal, 23 % and 15 % for Python (`overlap.py`).
  The plan now keeps the two apart. This is a trial on ten tasks that were also used to build the program, not a result: it says the room can be reached, no more.
- **Questions have a price.** They taught the methods to accept mishaps, because the changed check lets them pass: 7 % without questions, 31 % with them (no goal).
- **Where the room lies is a warning.** By kind of change, the error of the simplest method was 26 % where a part does not matter (five tasks), 35 % for another number (two tasks), and 7 % for the demand "nothing on the floor, no dish upside down" (three tasks), which a model expects anyway.
  The first kind often makes an odd person, one who is content with half of the order. The plan therefore reports the kinds apart, leaves the first out of the main result, and adds a more lifelike kind that still needs its own check for room.
- **EQL was not tried here.** Nothing on this page says how well it does.

### Does the model know these tasks by heart?

We gave the model the ten class names and asked for the check from memory (`memory_check.py`). It said ten times that it did not remember, and none of its ten guesses had the right numbers and parts. It does know the benchmark's helper functions. So for this model the tasks are not spoiled; another model has to be asked again.

### What went wrong on the way

- The first version of the best possible was wrong in 8 % of cases on the changed checks. The model had noticed that the hidden check contradicts the order, said so, and followed the order. The prompt now says that the hidden check is what the person wants. Only this row was run again; the old answers are in
  `results/answers_superseded_*.jsonl.gz`.
- The benchmark now and then draws other objects from the same seed. A saved end state is therefore only reopened in a kitchen whose start matches the record (`reopen` in `kitchen.py`). On all ten tasks the old checks then gave the same verdicts again.
- The benchmark's own boxes around things are too large, which put a drumstick below its plate. Heights and gaps now come from the real shapes.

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
| `audit.md` | the twenty checks read beside their instructions |
| `count_checks.py`, `open_tasks.py` | count the checks and open every task |
| `recipes.py`, `kitchen.py`, `build_states.py` | make the end states |
| `situation.py` | the facts known about a kitchen |
| `draw_state.py` | draws a saved end state |
| `room_check.py`, `questions.py`, `checks.py`, `language_model.py`, `prompts/` | the check for room |
| `hidden_changes.py`, `change_checks.py` | change the hidden checks by lot |
| `memory_check.py` | asks a model for the checks from memory |
| `score.py`, `overlap.py` | compute every number of the check for room |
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

    # the other side
    python room_check.py results/states results/answers <client> <model> 2
    python room_check.py results/changed results/answers_changed <client> <model> 2 results/changed_practice
    python score.py results/decisions_published.json.gz results/room_published.json results/contested.json
    python score.py results/decisions_changed.json.gz results/room_changed.json
    python overlap.py results/decisions_changed.json.gz results/answers_changed.jsonl.gz results/changed results/changed_practice
    python -m pytest test

`<client>` is the command-line client of the language model. At most three simulators fit into 15 GB of memory at once.

## Where this code breaks the repository's rules

The simulator's Python cannot import this repository's packages, so `kitchen.py` has two plain exceptions of its own, and three places catch errors: a spot that is not found, a task that does not open, and a check written by a language model that crashes. In each case the error itself is what is recorded.
Several methods take more than one parameter by position.
