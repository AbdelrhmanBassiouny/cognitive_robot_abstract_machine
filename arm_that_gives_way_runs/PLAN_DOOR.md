# The plan for the repaired door step, written before its runs

## What changed

Code under test: commit 8994277e99 of `robocasa-road/a-step-ends-at-the-end-stop`.

The step that opens the door is done once the hinge, as the simulation measures it, is at its goal (the
joint's own limit) and the hand gets no closer to its exact grip. Before, the exact grip was needed, and an
arm that gives way never got there. Also before, the step read the hinge from the controller's own belief
and not from the simulated door. A hinge that stops before its goal is a failure that names the hinge, where it
stands and where it was to go. No angle and no force were added.

## Tried before this plan (not counted)

- Old code, jammed door, seed 140: the hand slipped off, the door stood half way, and the step said "done". So this
  fault is older than the repair.
- New code, seed 140 free with both arms: open, no error. Jammed, seeds 140 and 141: fails and names the hinge at 0.525.
- A door that starts ajar falls open by its own weight, so the opening at the start is not varied.

## The runs

Job `door open`, five seeds (130 to 134), each with another stand of the robot (up to 7 cm and 0.1 rad off).
See `helpers/door_variants.py`. The door always starts shut.

| Name | Arm | Door |
| --- | --- | --- |
| `other_starts` | as it is | free |
| `other_starts+arm_gives_way` | gives way | free |
| `other_starts+door_jams` | as it is | its simulated hinge stops half way; the robot is not told |
| `other_starts+door_jams+arm_gives_way` | gives way | the same |

Then `rack out` with the arm that gives way, seeds 120, 121, 122.

Every run that starts counts. Nothing is changed after the first counted run.

## What is expected

- Free door: open and without an error in 5 of 5 both ways. One failure from a stand that is too far off would not
  surprise, but then with both arms.
- Jammed door: an error in 5 of 5 both ways, that names the hinge. Never "done". With the arm as it is, a
  collision error may come first in up to 2 runs, because the base and the arm go on pushing.
- The arm that gives way presses less on the jammed door than the arm as it is.
- Rack out: 3 of 3 without an error.

## What would prove the repair wrong

- a jammed door is called done once, or
- a free door still ends with the old error once, or
- the rack job fails where it did not before.
