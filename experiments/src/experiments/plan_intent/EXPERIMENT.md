# Can a plan say why its steps are there?

This experiment lives on the branch `experiment/queryable-plan-intent` and is not meant
to be merged. Its parts were written and committed in the order they stand here: the
questions before the hypothesis, the hypothesis before any code.

Paths without a package are in `coraplex/src/coraplex/robot_plans`, `demos/` is
`coraplex/demos`, line numbers are those of commit `89f25ea7f`, and `#` numbers are
issues and pull requests of this fork.

## Step 1: the questions people ask about plans

### Where they come from

Read were the comments and docstrings of all demos and of the actions and plan
transformations of coraplex, the messages of the 138 commits that touched
them since 20 October 2026, the titles of the 633 issues and pull requests of this fork and the texts of those
about plans, and the questions `experiments/querying.py` already asks. Every question
below is the question that one of these texts answers or asks. None is made up.

Three things about this evidence matter for what follows:

- Most questions were found *because somebody answered them in words*. That a comment
  answers them is therefore no news. What counts is what is left without the comment.
- Few steps have one. The demos and experiments list 171 steps in their composites; a
  comment stands above 8 of them. The seven steps of the HSR demo and the 24 of the
  Stretch demo have none.
- Nobody writes a comment for what is obvious. Nobody explains that a place needs the
  pick-up before it, while five texts explain a parking.

### The questions, and what answers them today

What there is, tried on three plans retold from demos for a PR2 (from the experiment on
comparing plans), run kinematically without ROS:

- **read**: the plan, the types of its steps, their docstrings;
- **query**: an entity query over the nodes of a plan or of a run, as in `querying.py`;
- **graph**: run the plan in simulation and read `RunCausalGraph`, whose `WorldStateEdge`s
  say which run left a degree of freedom or a frame where a later run read it. About ten
  lines, and 1.5 to 7 seconds of simulation;
- **diagnosis**: `FailureDiagnoser`, after a failure;
- **leave out**: build the plan without the step, run it, and compare how it ends. One
  more run for each step.

| | Question | Source | Answered today by |
|---|---|---|---|
| **A** | **What does the plan do?** | | |
| 1 | What does it do, in order? | `demos/coraplex_tracy_montessori_demo/README.md:41` | read |
| 2 | Which hole does which piece go into? | same, 59 | read |
| 3 | Which arm does this place use? | commit `a1713c267c` | read, query |
| 4 | What does this action turn into, and where does the detection go? | `examples/plan_transformations.md:63` | printing the expanded plan |
| **B** | **What happened?** | | |
| 5 | What did you just do? | `experiments/querying.py:298` | query |
| 6 | Which step is being executed? | #178 | query |
| 7 | How often did you try, and which fallback was used? | `experiments/querying.py:376`, 392 | query |
| 8 | What was changed in the world? | `experiments/querying.py:437` | query |
| **C** | **Why did it fail?** | | |
| 9 | Which earlier step left the robot where this reach stalls? | commit `fefb223d64` | diagnosis |
| 10 | Did the fingers miss the object or did it slip, and during which step? | commit `a0c03b2534` | diagnosis |
| 11 | Which step wound this joint up to its limit? | commit `46af01047b` | diagnosis |
| 12 | What could have made the grasp fail? | commit `058254a666` | diagnosis, from the causes a grasp declares |
| **D** | **What is promised before and after a step?** | | |
| 13 | What has to hold before an insertion? | #423, #617 | nothing: actions declare no conditions |
| 14 | When is an insertion done, as opposed to a place? | #423 | nothing, for the same reason |
| 15 | Which of the things the action promised did not come true? | #257 | nothing, for the same reason |
| **E** | **What does a step make possible for a later one?** | | |
| 16 | Which pick-up does this place release? | commit `8975740740` | graph: the frame `milk` |
| 17 | Why is there a drive before the pick-up? | `plan_transformations.py:225` | graph: the base |
| 18 | Why is the drawer opened before the pick-up? | `plan_transformations.py:222` | graph, not tried |
| 19 | Why does the gripper have to be open? | `demos/coraplex_failure_handling_demo/demo.py:5` | graph: the fingers |
| 20 | Why is the milk hung off the drawer once it lies in it? | `demos/coraplex_garmi_clean_up_demo/demo.py:603` | in part: leave out, if one looks at where the milk ends |
| 21 | Why look and detect again before the last approach? | `plan_transformations.py:92` | words only: a detection does not say what it changes |
| **F** | **What does a step avoid or keep up along the way?** | | |
| 22 | Why are the arms parked before driving? | GARMI demo, 388 | words only |
| 23 | Why does the robot turn on the spot between two drives? | `demos/coraplex_unitree_g1_warehouse_demo/demo.py:166` | words only |
| 24 | Why is the torso straightened after the pick-up? | same, 130 | words only |
| 25 | Why does the hand withdraw straight up before the arms are parked? | GARMI demo, 158 | words only |
| 26 | Why is the milk carried above the drawer first? | GARMI demo, 152 | words only |
| 27 | Why does the hand back off after letting go of a handle? | `actions/core/container.py:113` | words only |
| 28 | Why are the arms parked between opening the drawer and going on? | `plan_transformations.py:330` | words only |
| 29 | Why are the arms parked before the first action? | `plan_transformations.py:425` | words only |
| 30 | Why are the arms parked around a pick-up and a place? | `plan_transformations.py:398` | words only |
| 31 | Why is a goal for the hand kept while the fingers open? | `actions/core/placing.py:119` | words only |
| 32 | Why is the base held still while the arm reaches? | `actions/base.py:162` | words only |
| 33 | Why is Justin's torso kept upright while it uses a tool? | `robot_specific_plan_transformations.py:50` | words only |
| 34 | Why does something run beside the drive when the robot carries? | `actions/composite/carrying.py:25` | read: `KeepHeldBodyUpright` says it by its type |
| **G** | **What is it for?** | | |
| 35 | Which steps belong to stacking the second box? | `demos/coraplex_real_tracy/demo.py:207` | words only; `Sequence(name=...)` would do it for nothing |
| 36 | What was this step of a recorded run for? | #355 | read: the action holding it, if there is one |
| 37 | Why does it drive to the same place before and after the pick-up? | `experiments/sage_10k/demos.py:534` | nothing: the docstring states it without a reason |
| **H** | **Why this value, or this way?** | | |
| 38 | Why 1 cm above the hole, why grasped at this height? | Montessori README, 58 | words only |
| 39 | Why is the lift relative to the hand and not to the object? | commit `c6946e0caf` | words only |
| 40 | Why is this grasp tried first? | commit `ab2f40681c`, `querying/grasp_closeness.py` | read: `GraspsByCloseness` |
| 41 | Why the left arm? | Montessori README, 60 | words only |
| 42 | Why does it stand there? | GARMI demo, 226 | words only |

### What the trials showed

- **A, B and C are solved.** 12 of 12, each with one line or one existing class.
- **E is mostly solved, and says too much.** The graph found that the place needs the
  pick-up (`milk`) and the drive (the base). It also says that raising the torso, parking
  and straightening the torso are read by the pick-up or the place, because these read the
  joints they move themselves. Left out one at a time, 9 of the 17 steps of two of the
  plans changed nothing about how the plan ended, among them the raised torso: a graph
  edge says "was read", not "was needed".
- **F is not solved, and what exists misleads.** In the plan carrying a parcel between two
  stacks, the turn on the spot has no edge to any later step, and leaving it out changes
  nothing: the plan succeeds and the parcel ends in the same place. Both say "this step is
  useless". The demo says it is there so that the robot does not walk through the stack.
  The same goes for the parking and the straightened torso before the drive: they are
  joined to the place by edges that name the wrong reason, and leaving them out changes
  nothing. The reasons are about what would have happened *on the way*, and nothing looks
  there.
- **D is a gap that others are closing** with declared conditions and effects (#423, #617,
  #257). It is not taken up here.
- **G and H have no room for this idea.** A name for a composite answers 35. The reasons
  behind a number or a choice are nowhere in the code, so a typed reason would be the
  comment again, with more ceremony.

### Is there room?

For the idea as it was meant, a plan carrying its intent as objects next to its steps: no.
20 of the 42 questions are answered today, one of them in part, 3 are being answered by
declared conditions, and for G and H writing the intent down as objects adds nothing to
writing it down as a comment.

For one group there is: **F, what a step avoids or keeps up along the way.** 12 of its 13
questions are answered by words only. It is the group people most often felt they had to
explain, few steps have the words, and the tools that exist call such steps useless.
Everything needed to derive an answer is there: the plan can be run with and without the
step, and the world can be asked for distances and orientations at every tick.

## Step 2: what is tried, written before any code

### The problem, and who has it

Somebody who reads or changes a plan and meets a parking, a turn on the spot or a
withdrawal cannot tell from the plan whether it can go. If they try it and look at how the
plan ends, or ask for the causal graph, they are told that it can. It is noticed when the
arm hits something.

### Hypothesis

The reason for such a step can be derived with nobody writing it down: run the plan with
and without the step, watch what happens *on the way*, and state the differences as typed
objects, "without the parking, the robot touches the pillar during the drive". This names
the reason a developer would give, and it says so when a step has no purpose.

Three things are watched, chosen from what the questions of group F name, and nothing is
added to them for a single case:

- the robot, or what it holds, touches something else: distance 0 or less at any tick;
- a held object tilts: at least 15 degrees more than with the step;
- the plan fails, or an object ends at least 5 cm from where it ends with the step.

Not covered, and known beforehand: 31 and 32 are about a part of a step and not a step; 29
and 30 are about a robot that might start anywhere, while a run starts in one place; two
steps that each do what the other does would both be called useless.

### What is measured

The answer for a step is the list of differences, each given once, at the first later step
where it shows. It is **right** if it contains the reason written down below (the same kind
of difference, the same thing touched or tilted, the same later step) and at most two
others. For a step without a purpose the answer has to be empty.

| | Success | Refuted |
|---|---|---|
| Right answers, 11 steps used while building | at least 90 % | |
| Right answers, 22 steps set aside | at least 80 % (18) | below 60 % (13 or fewer) |
| Right answers, the 5 steps set aside that are about the way (marked *) | at least 4 | 2 or fewer |
| Lead over the best derived rival on the 5 steps, building and set aside, whose reason lies on the way | at least 4 steps | 2 or fewer |
| A purpose invented for a step without one, of the 6 set aside | at most 1 | 3 or more |
| Seconds for one step of a plan of six, this machine being busy | at most 60 | more than 300 |
| Words or fields a plan author has to write | 0 | any |

Anything between the two columns counts as "holds in part".

**The rivals:**

1. *A comment above the step.* Where there is one it is right, so it is measured on three
   other things: how often there is one (8 of 171 steps), the words to write, and whether it
   is still right when the world changes under it. The last two plans below are for this.
2. *The causal graph* there is already, from what each step reads and changes. Nobody writes
   anything. It gives the right answer if an edge leads from the step to the later step that
   is named; for a step without a purpose if no edge leaves it.
3. *Leaving the step out and looking at the end*, as in step 1.
4. *Leaving the step out and listing everything touched*, without comparing with the full
   plan. If this is as good, the comparison is not worth it.

**Are typed objects worth it over a printed list?** Four questions are put to the answers
with the entity query language: why is this step here, which steps keep the robot clear of
this thing, which steps can go, which steps does this step rely on. Each is also written as
a plain comprehension over the same objects. If no query is shorter or says something the
comprehension does not, the query language adds nothing *here*, and that is written down.

### The cases

A PR2 made of boxes, without ROS, whose base really drives through the controller, so that
there are places on the way. Collision avoidance is off. Without a parking, its arms are
stretched out a metre in front of it. The reasons are those of the developers of the
demos, retold for this scene; for the other steps they are what is plain from the plan.

*Used while building:*

| Plan | Step | Reason |
|---|---|---|
| **pillar**: from the start, past a pillar, to a counter; from there to a table (22) | 0 park | robot does not touch the pillar during 1 |
| | 1 drive to the counter | 2 fails without it |
| | 2 pick the milk up | 4 fails without it |
| | 3 drive to the table | 4 fails without it |
| | 4 place the milk | the milk ends elsewhere without it |
| | 5 park | none |
| **stacks**: from one stack past its taller neighbour to the other side, starting parked (23) | 0 pick the milk up | 3 fails without it |
| | 1 turn on the spot | robot or milk does not touch the neighbour during 2 |
| | 2 drive | 3 fails without it |
| | 3 place the milk | the milk ends elsewhere without it |
| | 4 park | none |

*Set aside, written before the program, run once at the end:*

| Plan | Step | Reason |
|---|---|---|
| **tray**: with the base standing still, put the milk into a tray with walls, from above (25, 26, 27). Differs in kind: arm motions, and what is held or let go is what would be hit | 0 pick the milk up from above | the milk ends elsewhere without it |
| | 1 carry it above the tray * | the milk does not touch the tray during 2 |
| | 2 lower it | the milk ends elsewhere without it |
| | 3 let go | the milk ends elsewhere without it |
| | 4 withdraw straight up * | the hand does not touch the milk or the tray during 5 |
| | 5 park | none |
| **upright**: carry milk grasped from above to a table with nothing in the way (24, 34). Differs in kind: nothing is touched, something tilts | 0 pick the milk up from above | 4 fails without it |
| | 1 park | none |
| | 2 turn the milk upright again * | the milk is not tilted during 3 |
| | 3 drive | 4 fails without it |
| | 4 place the milk | the milk ends elsewhere without it |
| **pillar gone**: the first plan, unchanged, in a world without the pillar | 0 park * | none; a comment would now be wrong |
| | 1 to 5 | as above |
| **stacks gone**: the second plan, unchanged, in a world without the taller neighbour | 1 turn on the spot * | none; a comment would now be wrong |
| | 0, 2 to 4 | as above |

The steps on the way with a reason are pillar 0, stacks 1, tray 1 and 4 and upright 2. The
6 steps set aside without a purpose are tray 5, upright 1, pillar gone 0 and 5, and stacks
gone 1 and 4.

If a full plan of the cases set aside does not run, or itself touches what it is meant to
avoid, the scene is put right and that is written down; the program stays as it is.

### What would refute it

Any entry of the last column. Beyond the table: if the program finds the reasons only in
the plans used while building, it found the pillar and not a principle.

### What was checked before this was written

That the PR2 stretches its arms by a metre at rest and folds them to about 0.7 m when
parked, that a drive through the controller passes places on the way and takes under a
second, and that distances between boxes can be asked for. No comparison had been written.
