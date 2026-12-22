# Can a robot tell where its failure came from?

## Protocol, committed before any pilot run

**Task.** A Panda picks a can out of a bin with three other objects and puts it in the can's own
compartment of a second bin.

**Real world.** robosuite 1.5.2's published `PickPlace` scene, Panda, objects and operational space
controller in MuJoCo 3.3.1, with friction contact. Nothing of this repository's stack is imported
there. Every run draws the scene, the can's mass (0.25-0.40 kg) and friction (0.5-0.8), a fixed
error of the camera (3 mm) and of the tool offset (1 mm), and sensor noise. Joint and force
readings arrive 0.1 s late.

**Belief.** The robot reads: joint positions as a fingertip position, motor torques, finger opening,
wrist force, a fixed camera that reports the can's pose, a camera on the wrist. The two cameras are
noisy poses, not image recognition. The wrist camera is assumed to name objects rightly and to be
well calibrated.

**Success.** `RealWorld.judge_success`: from raw state and contacts only, the can's centre lies in its
compartment below the rim, it touches the second bin and not the robot, and it moved less than 1 cm in
the last 0.5 s. robosuite's own checker is not used.

**Feasibility.** 10 runs without a fault (seed 101). It passes with at least 8 successes.

**Faults** (`faults.py`; pilot seed 303; 5 strengths each; 8 runs without a fault; 6 pairs):

| Kind | Source | Weakest to strongest |
|---|---|---|
| biased pose | perception | fixed camera off by 3 to 6 cm |
| confused object | perception | the bread or the milk is reported as the can |
| heavy object | object | 1.5 to 3 kg |
| slippery object | object | friction 0.14 to 0.05 |
| weak gripper | capability | at most 2.4 to 1 N per finger instead of the 10 asked for |
| sluggish arm | control | 5 to 1.5 % of the controller's stiffness |
| object pushed | external | knocked 4 to 9 cm while the arm moves above it, or while it descends |
| object taken | external | pulled away during the transfer, the lift, or before the grasp |
| wrong tool offset | parameter | fingertips taken to be 3 to 6 cm from where they are |
| wrong closing width | parameter | closes to 5.2 to 7 cm; the can is 5 cm wide |
| wrong plan | plan | close missing, lift missing, close before descend, open missing, lower before transfer |

Not covered: an object out of reach, a wrong line of code, a badly tuned (oscillating) controller.

**Methods.** All read only `evidence.py` or the trace it prints, for runs that failed.

- (a) coraplex's `FailureDiagnoser`, fed with the recorded steps and finger openings
  (`replay_diagnosis.py`). Its answer maps to sources by what its text tells the reader to check:
  never held -> where the fingers closed, so perception or parameter; held and lost -> the object's
  mass or friction or the squeeze, so object or capability; nothing noticed -> cannot tell.
- (b1) `EffectRule`: thresholds. (b2) `EffectClassifier`: a random forest trained on the development
  runs. Thresholds and training use only the development runs (seed 202).
- (c) a language model reading the text trace, `reader_prompt.md`, fresh readers, blind to the fault.
- (d) `ProbingRule`: the effect rule, and where it leaves several sources or none, first comparing the
  two cameras, then a small lift with the usual squeeze.

**Scoring.** On failed runs with one fault: right (names one source, the true one), wrong (names one,
not the true one), cannot tell (names several or none). "Cannot tell" is honest if the true source is
among the named ones. Runs with two faults: right if one of the two is named, and counted apart.

**Recoveries** (`recovery.py`) all start from the same failed state. Without attribution: retry, retry
up to three times, careful (closer look, harder squeeze, slower), everything (careful, factory
parameters, reference plan). With it: the recovery suited to the source. Weak gripper: ask for help,
which counts as not solved. (d) really performs its probes and goes on from where they leave the scene.
A failed run counts as solvable if any recovery solved it.

**Added on request after the pilot had started, before any answer was read or scored.** About ten of the
69 trials had run. No trial was changed or repeated, and the decision rule below does not use these.

- Who caused the unexpected effect? The sources are grouped: the robot itself (perception, capability,
  control, parameter, plan), another actor (external), the environment or object (object), nobody (none).
  This is scored over all runs, those without a fault included. A method that says nothing about a run
  that went well counts as "nobody"; probes are only made after a failure.
- Every method states a confidence with a single answer. The classifier states its probability and the
  language model a number. The rules state how often that answer was right on the development runs,
  (right + 1) / (given + 2). coraplex's diagnosis states none.
- The language model copies the observations it relies on, and `score.py` counts how many are really
  in the trace. That a citation is there does not show that it supports the explanation.
- So the reader prompt changed: it asks for those two things, and it also gets the runs that went well,
  with a first line saying what a person told the robot about the outcome.

**Corrected after the first scoring.** The first pilot run showed that not even a healthy robot with the
right plan solved the task on a second attempt. The cause was in our own controller use: coming back
from the second bin, the arm reached its elbow's limit, stretched out, and stopped 4 to 7 cm short.
Driving the fingertips home first (second pilot run) helped only partly. Now the joints are driven back
to where they were at the start, by motor torques, before every probe and every recovery, and each run
notes the joint error that is left. The fix was checked on development runs only, but the need for it
was seen on pilot runs. All 69 runs were repeated each time with the same seeds; rules, thresholds,
faults and the decision rule stayed as they were. The first attempts, and so everything methods (a) to
(c) read, are not touched by this. The spoiled results are kept in `results/pilot_with_stuck_arm` and
`results/pilot_with_partly_stuck_arm`; nothing is concluded from their probes and recoveries.

**Decision rule.**

1. The source can be told apart if the best method is right in at least 70 % of failed one-fault runs.
2. Probing helps if (d) is right in at least 10 points more of them than the best passive method.
3. If (b1) or (b2) is right in at least 90 %, a simple baseline is enough and (c) and (d) are not worth
   more work on this task.
4. Attribution is worth it if (d)'s recovery, probes included, solves at least 15 points more of the
   solvable failed runs than three retries, and either solves at least 10 points more than the better of
   careful and everything, or solves as many (within 5 points) in at least 25 % less robot time.
   Otherwise: stop or change.

The numbers are pilot numbers: about 5 runs per kind, one task, one robot.
