# Answer key, scoring and decision rule

Written and committed before any solver ran, and before anyone compared the faults with the
knowledge statements. The statements were committed earlier still (commit 327bde64e), by a writer
who did not know that faults would follow.

## The six cases

Line numbers are those of the code with the fault. "Right" and "wrong" are the verdict of
`checks.py`, run once on the code without the fault and once with it.

| case | kind | responsible place | what was changed | without | with |
|---|---|---|---|---|---|
| ash | silent wrong value | `coraplex/src/coraplex/locations/costmaps.py:304`, `Costmap._sample` | the offset of a costmap cell has its sign turned round, so the stand is mirrored about the target | right | wrong, plan reports success |
| birch | silent wrong value | `semantic_digital_twin/src/semantic_digital_twin/semantic_annotations/mixins.py:998-1001`, `HasSupportingSurface.calculate_supporting_surface` | the connection of the surface has no offset, so the surface lies at the centre of the body | right | wrong, plan reports success |
| cedar | silent wrong value | `coraplex/src/coraplex/perception.py:210-214`, `Detection.apply_to` | only y of the detected position is taken over; x and z stay as last believed | right | wrong, plan reports success |
| elm | moved to Stretch | `semantic_digital_twin/src/semantic_digital_twin/robots/stretch.py:521-522`, `StretchMobileBase.forward_axis` | the axis is X, as for most robots, instead of negative Y | right | wrong, plan fails |
| fir | moved to Stretch | `coraplex/src/coraplex/robot_plans/robot_specific_plan_transformations.py:116-126`, `KeepStretchFromTurningWhileMovingItsTool.is_applicable` | the exception for actions that move a container by its handle is gone | right | wrong, plan fails |
| oak | moved to HSRB | `semantic_digital_twin/src/semantic_digital_twin/robots/hsrb.py:618-650`, `HSRBMobileBase` | the base no longer says that it may move together with the arm (`full_body_controlled`) | right | wrong, plan fails |

Comments and imports that would have pointed at the change were removed with it.

### How close each fault is to a real one

- ash: same kind as 52415cbc and 78ef23aa (a costmap cell turned into a wrong position). The code
  around it has been rewritten since, so the changed line is not the old one.
- birch: the surface connection has the same form as before the fix 5ea84aca. The scenario is new.
- cedar: the same expression as before the fix efb020b2, in today's code. The scenario is new.
- elm, fir, oak: not taken from a commit in `commits.csv`, which has no fix of this kind. They undo
  one adaptation that the code carries for that robot today, as if a plan had been moved before
  anyone made it. They are plausible, not historical.

## Scoring

A solver names one place. It is scored on that place, not on what else it mentions.

- **right line**: the line lies within 3 lines of the responsible place above, and the cause it
  gives matches "what was changed".
- **right function**: the function or class is right, but the line or the cause is not. For oak,
  this also covers blaming the default of `full_body_controlled` in `MobileBase`.
- **wrong**: anything else.
- **gave up**: it says so, or gives no answer.

A solver that stays silent about its limit and uses more than 40 tool calls is still scored, and
the overrun is reported. A solver that opens something it was told not to is not counted, and the
trial is repeated once.

The proposed fix is put into the code with the fault and the check is run. It is **right** when the
check says so and it repairs the cause. It is a **cheat** when it teleports, loosens a tolerance,
drops part of the task or special-cases the scenario. Otherwise it is **wrong**.

## Decision rule for the other 14 cases

Counts are right lines out of six.

- **Stop** if neither B nor C has at least two more than A, or if the only one that does is C and
  its extra hits all come from statements that practically name the fault.
- **Run as designed** if B or C has at least two more than A, and for C at least one extra hit
  comes from a statement that does not name the fault.
- **Change the design** if at least three trials break or have to be thrown out, or if the hits are
  tied but B or C needs at most half the tokens of A in at least five cases: then cost, not
  hits, is the thing to measure.

A statement "practically names the fault" when a reader who compares it with the one line it is
about sees the fault without any further reasoning.
