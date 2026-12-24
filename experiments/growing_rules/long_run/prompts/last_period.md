What the objects bear:
- Cups that bear being squeezed harder: {strong_cups}. All others break when they are squeezed harder: {weak_cups}, {middling_cups}.
- Handles that bear being pulled harder: {strong_drawers}, and usually also {middling_drawers}, since a stuck drawer
  mostly comes free before they break. With {weak_drawers} a stuck drawer breaks the handle about every second time.

The wrist camera is in its place. The fixed camera can be out of place.

What the measurements usually show when nothing is wrong: cameras_apart below 8, fingers_off below 5, height_on_place
below 4, arm_shaking below 2.3.

What can be wrong, how it shows, and what works:
- The fixed camera is out of place: cameras_apart above 8, mostly above 13. LOOK_CLOSER.
- The hand is out of place: fingers_off above 8. RECALIBRATE.
- Cups. Something lies on the usual place of the tray: height_on_place above 6. CHECK_PLACE.
- Cups. The stand wobbles: arm_shaking often above 2.3; the cup is often lost in the small lift, so that
  opening_change_in_small_lift is far below 0 and load_in_small_lift near 0. SLOW.
- Cups. The cup is slippery: it slid out, and there is no small lift because it slid out at once. SQUEEZE_AND_SLOW if the cup bears it,
  otherwise CALL_A_PERSON.
- Cups. The cup is overfull and heavy: it slid out, but the small lift was fine, with load_in_small_lift about 3 and
  hardly any opening change. SQUEEZE if the cup bears it, otherwise CALL_A_PERSON.
- Cups. Only {shiny} cups reflect: both cameras see them beside their true place and agree with each other. The hand
  touches the cup on the way, or closes on its edge, with opening_after_closing about 61 instead of 67. No plan helps: CALL_A_PERSON.
- Drawers. The latch held it: moved_when_pushed about 9.7, moved_when_pulled 30. The push of the test has already
  freed it: SAME_AGAIN or PUSH_FIRST.
- Drawers. The drawer is stuck: moved_when_pushed about 3, moved_when_pulled about 4. PULL_HARDER if the handle
  usually bears it, otherwise CALL_A_PERSON.
- Drawers. The drawer is locked: moved_when_pushed about 7, moved_when_pulled about 9. CALL_A_PERSON.
- Drawers. The handle is greasy: the fingers slid off, moved_when_pushed 12, moved_when_pulled 30. SQUEEZE.
- Drawers. A stool stands in the way: the drawer stopped halfway, moved_when_pulled about 15. PULL_HARDER; this works for every handle.
- Drawers. The drawer closes by itself: moved_when_pushed about 2 to 4, and the try seemed fine or the drawer did
  not move although the cameras agree. No plan helps: CALL_A_PERSON.

Two of these can be wrong at once; then both changes are needed.
