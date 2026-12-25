This is about a robot arm in a workshop. It takes cups with a drink from a worktop and puts them on a tray, and it
opens drawers at their handles. When its first try fails, it measures some things and does a few small tests; then
one plan is chosen for what it does next.

What the plans mean:

{plans}

What each result counts: the task is solved +1; a person is called 0; the plan is carried out, but the task is not
solved and nothing breaks -0.25; the cup or the handle breaks, or the drink spills -1.

What the robot knows of a failure. All measurements are noisy, and more than one thing can be wrong at once:

{attributes}

Which measurements there can be:

- Only a cup has arm_shaking, height_when_touched, load_after_lift, height_when_put_down, shaking_after_swing,
  height_on_place, load_in_small_lift and opening_change_in_small_lift. Only a drawer has way_left_when_touched,
  hand_moved, handle_moved, moved_when_pushed and moved_when_pulled.
- height_when_touched and way_left_when_touched are there only when the try ended with TOUCHED_ON_THE_WAY.
- opening_after_closing is missing when the try ended with TOUCHED_ON_THE_WAY; load_after_lift, opening_after_moving
  and hand_moved are missing when it ended with TOUCHED_ON_THE_WAY or CLOSED_ON_NOTHING.
- Only a drawer can end with DID_NOT_MOVE or STOPPED_HALFWAY.
- Where a test was not possible, its measurements are missing as well.

The names: ObjectKind is CUP or DRAWER; Ending is {endings}; Colour is {colours}.

The workshop changes from time to time: other cups and drawers are delivered, parts of the robot are exchanged, new
things go wrong. Nobody announces it. The robot has met {after} failures so far, numbered from 0 to {last}.

One written demand holds always: {demand}
