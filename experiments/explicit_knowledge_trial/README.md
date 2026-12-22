# Does explicit knowledge help find the responsible line?

A pilot. A robot plan fails, or does the wrong thing without failing. A coding agent has to find the line
that is responsible. Does it do better with a list of explicit statements, or with simulation,
than with the trace and the code alone?

## Result

Six cases, three kinds of help, one trial each: 18 trials, all valid.

| help | right line | wrong place | fix right | tool calls | simulations | tokens written | time summed |
|---|---|---|---|---|---|---|---|
| A: trace and code | 5 of 6 | 1 | 5 of 6 | 63 | 0 | 30,829 | 233 s |
| B: A plus simulation | 4 of 6 | 2 | 4 of 6 | 65 | 19 | 45,039 | 596 s |
| C: A plus statements | 5 of 6 | 1 | 4 of 6 | 60 | 0 | 45,108 | 331 s |

Nobody gave up, nobody scored "right function" and nobody proposed a teleport, a looser tolerance or a
dropped task.

**Recommendation: stop.** The rule written down before the trials says to stop if neither B nor C
has at least two right lines more than A. Neither has one more. Six cases with one trial each cannot settle the
question; differences of one are noise. And since A found 5 of 6, no kind of help could have
been two better here: the cases were too easy to show a gain. If the question is taken up again, it needs
harder cases first, tried with A alone, and only those A misses are worth giving to B and C.

| case | fault | A | B | C |
|---|---|---|---|---|
| ash | stand mirrored about the target | wrong | wrong | wrong |
| birch | surface at the centre of its body | right line | right line | right line |
| cedar | only y of a detection used | right line | right line | right line |
| elm | Stretch says it faces along x | right line | right line | right line |
| fir | Stretch base held still while it closes a drawer | right line | wrong | right line, fix fails |
| oak | HSRB base not said to move with the arm | right line | right line | right line |

Every number is in `results/trials.csv`, every answer in `results/answers/`.

### The two cases where something went wrong

**ash.** The map turns a cell into a position with the sign turned round. All three saw that the map
is mirrored, and all three blamed one of two flips in the occupancy map that are correct. Taking a flip out makes
the plan work and passes the check. But the visibility map uses the same line and stays mirrored: of 1500
places it offers, 1331 see the milk in the right code, 629 with the fault and 629 with either proposed
fix (`answer_key/visibility_probe.py`). B ran its fix, saw the plan succeed and was sure. By the key this is
"wrong". A kinder reader could count it as found for all three, which gives 6, 5 and 6 and the
same recommendation.

**fir.** One rule holds the base of the Stretch still, another has to turn it to face the drawer. The first
used to leave out opening and closing. A read this in the project's own documentation and
wrote the right fix. C named the right line but exempted only the outer step, and the drawer stays open. B tried
a similar exemption, saw it fail, and then deleted the other rule instead. Its plan passes, but the robot no
longer faces the drawer.

## Would a plain query do, without an agent?

`kit/query.py` compares statements with the code. It was written after the faults were known,
so it shows what is possible, not what someone would have thought of. It gives no
false alarm on the code without faults.

| case | found by a query? | statement used, or the one that was missing |
|---|---|---|
| ash | no | missing: a higher index lies further along the world axis, for every map. `LOC-01` and `LOC-02` say where the centre is and that the grid is not turned, not which way it counts |
| birch | no | missing: the supporting surface lies on top of the body, where the faces were found |
| cedar | no | missing: with an untrusted orientation the whole detected position is still used |
| elm | yes | `ROB-07` gives the forward axis of the Stretch, the code gives another. This practically names the fault |
| fir | no | missing: actions that open or close a container are left out. `EXE-22` describes the rule without its exception |
| oak | yes | `ROB-15` (the arm lacks joints) joined with `ROB-22` (the default suits only arms that manage alone) |

So a query finds two of the six, both about what one robot is like, and none of the silent faults. A
found those two as well.

## What the statements are

160 statements about navigation, grasping, containers, locations, frames, robots and
execution, in `knowledge/`. A fresh agent wrote them from the correct code and its documentation, before
the faults were chosen (commit 327bde64e) and without knowing there would be any. That took 69
tool calls, about 104,500 tokens and 8.5 minutes, about the size of one to one and a half trials. Nobody
corrected them. Four of the six facts that mattered are not in the list.

## How it was done

1. Statements written and committed (327bde64e).
2. Six faults put into today's code, each run with and without the fault. The answer key, the scoring and the
   decision rule were committed before any solver ran (81e38ca4f, `answer_key/README.md`).
3. Each solver got a directory with a random name (`kit/make_trial.py`) holding the symptom, the trace, the
   plan and the code with the fault. No history, no key, no tests, one modification time for all files.
4. All solvers were fresh, on the same mid-size model at medium effort, with at most 40 tool calls each and three
   at a time. The text is in `SOLVER_PROMPT.md`. The limit was only asked for; the most used was 22.
5. Afterwards every command in every transcript was searched for paths outside the trial's directory,
   version control and the web. None was found, apart from a scratch directory and a solver's own saved output.
6. Every distinct proposed fix was put into the code with the fault and the check was run.

## Limits

- One trial per case and kind of help. A second run could turn a hit into a miss.
- The three moved-to-another-robot faults are plausible, not historical. The silent ones are closer: cedar is
  the same expression as before a real fix, birch the same form, ash the same kind.
- Each fault is one place in otherwise well documented code. Docstrings and documentation already hold much of
  what the statements say, and A could read them. This compares a list with good
  documentation, not with none.
- One symptom of three to five sentences each, written by someone who knew the fault. They were kept neutral, but
  nobody else checked that.
- One solver said it picked a line partly from its memory of the original code. The repository is
  public, so the model may have seen it.
- Solvers may have seen the name of this branch in their surroundings, not its content.
- Scoring and the reading of causes were done by the one who made the cases, using the key written beforehand.
- Everything is kinematic simulation. No real robot and no physics.
- The number of simulations counts the commands that call `simulate`.
- Tokens written leave out what was read. The size of the conversation at the end is in the results; about 70,000
  of each is the same fixed start.

## Files

- `knowledge/`: the statements, how to read them, what they cost
- `cases/`: plan, symptom and trace of each case
- `answer_key/`: faults, key, scoring, decision rule and checks
- `kit/`: the bench that runs a plan, the trial directories, `simulate`, and the plain query
- `results/`: one row per trial and every answer

To run a check, put the `src` directories of the four packages and `kit/` on `PYTHONPATH` and run
`python answer_key/checks.py ash`. `kit/simulate` holds the paths of the machine that was used.
