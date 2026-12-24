# Saying what we mean

Tell a household robot "clear the sink area" and it may do something you did not mean. **Which way of writing down a goal catches such a misunderstanding before the
robot acts?** A goal can stay unwritten, be a small Python check, or be a condition in EQL (this repository's query language) that is read back in plain words. And the robot may first ask a few questions, or not.

This folder holds the preparation of a long experiment on that question, and **no result of it**: is there usable material, what exactly will be run, and is there room for any method to be better than the simplest one? The long
run starts only after the user has seen this.

| | |
| --- | --- |
| Is the material usable? | Yes, with one warning, below |
| The plan of the long experiment | `design.md` |
| Is there room? | Still running |

## Step 1: is the material usable?

The material is [RoboCasa365](https://arxiv.org/abs/2603.04356), a set of simulated kitchen tasks. Each has an instruction and a program that says whether the task is done: the *hidden check*. Our methods never see it, so it can judge them.

- **Licence: fine.** Code MIT, objects and kitchens CC BY 4.0. Some objects were taken from a public collection whose single objects may carry licences of their own; that was not looked up. Nothing of it is copied here except the source text of ten checks (MIT, see "Whose work this is").
- **It runs here**, on 4 processor cores with 15 GB of memory and no graphics card. It takes 23 GB of disk. One kitchen opens in about 7 seconds. Pictures can be drawn from saved joint positions (`draw_state.py`), which a later video needs.
- **364 of the 365 tasks we tried open.** `ServeMealJuice` fails with an error of its own on both kitchens tried. `PrepareBroilingStation` was already "done" at the start in the kitchen we opened.
- **314 task classes can be used**: they open, have a check of their own, and that check reads only how the kitchen is now. 30 of the 352 checks count something on the way, such as how long water ran over the lettuce, so no end state is enough for them.
- **About one check in three does not say what its instruction says.** Of 20 drawn by lot, 1 is wrong, 4 leave something out, 2 are stricter, 2 need the history and 11 fit. Each is listed in [`audit.md`](audit.md). Six of these findings were also shown in the simulator. Three of them:
  - "Clear the mugs and bowl far away from the sink" is measured from the *food in the sink*. Carry the food away, leave every dish, and the check says done.
  - "Place one drumstick on each plate on the dining counter" passes with a plate standing on the floor.
  - In the hot dog task, a sausage lying in the bun on the plate is refused, because the sausage must touch the plate itself.
- **The warning.** The checks are not a perfect record of what a person wanted. The long run therefore reads every drawn check beside its instruction first, and reports tasks with a faulty check apart.
  Also, the paper says the authors wrote the code, from ideas a language model gave; it does not say that no model wrote any check, and one helper function carries the note "From ChatGPT". "Checks written by people" is what the authors claim, not something we could prove.
- **A model may have seen these tasks**: they have been public since at least March 2026. The plan answers this with changed checks that are nowhere on the internet, and by asking the model beforehand to write each check from memory (`design.md`).

Because it is usable, no other source was needed.

### Is the audit itself right?

One language model read the 20 checks, and no person did. What was shown in the simulator does not depend on that reading. The rest does.

## Step 2: the plan

`design.md` is being written.

## Step 3: is there room?

Still running.

## How end states are made

`recipes.py` says for each task what to put where and which door to move. From that, the same rules make end states for every task: everything done; one step left out; a thing beside its target; upside down; on the floor; a door open by
a little; a bystander knocked over. `kitchen.py` puts the things there, lets the simulator's physics run for about two seconds, and then asks the hidden check. **The check decides, not the name of the end state**: the name only says what was tried, and things fall, slide and roll.
A drawer that was set to 80 % open slid back to 39 %, for example; the record holds where it ended.

What a method gets to know of a kitchen is a list of facts: for each thing its place, height, tilt, what it touches, what it is inside of and the gaps to other things; for each door how far it is open (`situation.py`). The list was made to be enough for the hidden checks, and the last row
of the room check tests that.

## Whose work this is

Tasks, instructions and checks: RoboCasa, MIT licence, © its authors, version 1.0.1 at commit `8471065f52d088a0070d310c0d6ed599d099089e`. The ten files in `results/states` contain the source text of one check each. Simulator: robosuite at commit `5ce6643f3092639d08f7b0f90ed1c6a84f50552c`, MIT licence.

## Files

| file | what it does |
| --- | --- |
| `design.md` | the plan of the long experiment |
| `audit.md` | the twenty checks read beside their instructions |
| `count_checks.py`, `open_tasks.py` | count the checks and open every task |
| `recipes.py`, `kitchen.py`, `build_states.py` | make the end states |
| `situation.py` | the facts known about a kitchen |
| `draw_state.py` | draws a saved end state |
| `room_check.py`, `checks.py`, `language_model.py`, `prompts/` | the check for room |
| `score.py` | computes every number of the check for room |
| `smallest_planner.py` | the smallest sound planner for EQL goals, see `design.md` |
| `results/` | end states, answers, decisions and tables |
| `test/` | tests of the parts that need no simulator |

## Running it again

The simulator needs Python 3.11, and EQL 3.12 or newer, so there are two environments that exchange files.

    # simulator side: robosuite and RoboCasa at the commits above, with all three object collections
    export NUMBA_DISABLE_JIT=1 MUJOCO_GL=osmesa
    python build_states.py ClearSinkArea 1 results/states
    python draw_state.py results/states/ClearSinkArea_1.json "all steps" picture.png

    # the other side
    python room_check.py results/states results/answers <client> <model> 2
    python score.py results/answers.json results/room.json
    python -m pytest test

`<client>` is the command-line client of the language model. At most three simulators fit into 15 GB of memory at once.

## Where this code breaks the repository's rules

The simulator's Python cannot import this repository's packages, so `kitchen.py` has a plain exception of its own, and three places catch errors: a spot that is not found, a task that does not open, and a check written by a language model that crashes. In each case the error itself is what is recorded.
Several methods take more than one parameter by position.
