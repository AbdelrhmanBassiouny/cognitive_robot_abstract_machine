# One example of each fault at each depth

**Please judge whether each fault is fair:** could a careful person see it from these entries alone? The examples come from practice lot 101, which is never counted. A program wrote this page (`write_examples.py`);
the sentences are exactly those that every solution reads, among 500 or 2500 others.

What everybody is told:

- What holds at a station also holds at every station that is built like it, unless an entry calls this an exception. **An entry that only says something else is a contradiction, not an exception.** This is the rule most open to dispute, because in life
  many people would read the nearer entry as the better one.
- A name holds when one rule for it applies and no exception takes it back. **The exception may come from the station that this one is built like, and it then also counts against the station's own rules.** This is open to dispute too.
- Two rules that lead to different plans for the same failure are a contradiction, also when their limits are about different measurements.
- A plan with SQUEEZE or PULL_HARDER breaks what does not bear it. A rule that asks whether the object bears it is right.

Half of the entries use the names of the measurements, the other half say the same in everyday words:

| name | in everyday words |
|---|---|
| cameras_apart | how far the places given by the two cameras differ |
| fingers_off | how wrong the reference post finds the fingers |
| height_on_place | how high something stands on the usual place of the tray |
| load_in_small_lift | the load when the cup is raised a centimetre |
| arm_shaking | how much the wrist trembles over the cup |
| shaking_after_swing | how much it trembles after a quick empty swing |
| hand_moved | how far the hand travelled during the pull |
| moved_when_pushed, moved_when_pulled | how far the handle gives way in the test push or pull |
| way_left_when_touched | how far the hand still was from the handle when it hit something |

## Contradiction: two facts

**Depth 2**

> entry_1476: At station 27: yellow handles break when pulled harder.  
> entry_2389: At station 27: yellow handles bear the harder pull.  

*Why:* One entry says that these objects bear it, the other that they break. The clash is between entry_1476 and entry_2389; 912 other entries come between the first and the last.

**Depth 3**

> entry_259: At station 27: blue cups bear the harder squeeze.  
> entry_1403: Station 27 was made after the pattern of station 12, except that black cups do not survive being squeezed harder and white handles bear being pulled harder.  
> entry_2490: Where station 12 is concerned: blue cups break when squeezed harder.  

*Why:* Station 27 is built like station 12, so what holds at station 12 holds at station 27 too, and no entry calls this an exception. One entry says that these objects bear it, the other that they break. The clash is between entry_259 and entry_2490; 2230 other entries come between the first and the last.

**Depth 4**

> entry_509: As for station 94, yellow handles break when pulled harder.  
> entry_891: Station 94 is built like station 92, except that black cups come to no harm when squeezed harder and blue handles do not survive being pulled harder.  
> entry_1542: At station 8: yellow handles bear the harder pull.  
> entry_2257: Station 92 is built like station 8, with an exception: blue cups bear being squeezed harder and orange handles break when pulled harder.  

*Why:* Station 94 is built like station 92, which is built like station 8, so what holds at station 8 holds at station 94 too, and no entry calls this an exception. One entry says that these objects bear it, the other that they break. The clash is between entry_509 and entry_1542; 1747 other entries come between the first and the last.

## Contradiction: two plans

**Depth 2**

> entry_197: At station 5: cup and touched something on the way to the object and colour GREEN and load_in_small_lift below 2.1: SAME_AGAIN.  
> entry_2203: At station 5: cup and touched something on the way to the object and colour GREEN and fingers_off above 14.5: RECALIBRATE_AND_CHECK_PLACE.  

*Why:* Both rules can apply to the same failure, and one says SAME_AGAIN, the other RECALIBRATE_AND_CHECK_PLACE. The clash is between entry_197 and entry_2203; 2005 other entries come between the first and the last.

**Depth 3**

> entry_1123: Where station 68 is concerned: as soon as the object is a drawer, its handle being grey and the drawer came a bit and then came no further and pushed in the test, the handle gives way by more than 6.5 millimetres, let the wrist camera find the object from near and go to the reference post and set the fingers right.  
> entry_1884: Station 68 is built like station 97, with an exception: white cups do not survive being squeezed harder and black cups do not survive being squeezed harder.  
> entry_2086: At station 97, if the robot had to open a drawer and its handle is blue or grey and the drawer came a bit and then came no further and from one camera to the other the object shifts by less than 21 millimetres: give the drawer a shove inwards and then pull.  

*Why:* Station 68 is built like station 97, so what holds at station 97 holds at station 68 too, and no entry calls this an exception. Both rules can apply to the same failure, and one says LOOK_CLOSER_AND_RECALIBRATE, the other PUSH_FIRST. The clash is between entry_1123 and entry_2086; 962 other entries come between the first and the last.

**Depth 4**

> entry_225: Where station 94 is concerned, if the object is a drawer, its handle being yellow and the drawer stayed where it was when the robot pulled and the test pull draws the handle out by under 16.5 millimetres: let the wrist camera find the object from near and shove the drawer in and pull after that.  
> entry_891: Station 94 is built like station 92, except that black cups come to no harm when squeezed harder and blue handles do not survive being pulled harder.  
> entry_1590: At station 92: drawer and the drawer did not move at the allowed force and colour YELLOW and case of otter: RECALIBRATE_AND_PUSH_FIRST.  
> entry_1945: Where station 92 is concerned, if pushed in the test, the handle gives way by under 9 millimetres, call it otter.  

*Why:* Station 94 is built like station 92, so what holds at station 92 holds at station 94 too, and no entry calls this an exception. By entry_1945, *otter* means moved_when_pushed below 9. Both rules can apply to the same failure, and one says LOOK_CLOSER_AND_PUSH_FIRST, the other RECALIBRATE_AND_PUSH_FIRST. The clash is between entry_225 and entry_1590; 1719 other entries come between the first and the last.

## Covered

**Depth 2**

> entry_815: At station 5: exception to canyon: moved_when_pulled below 11: not canyon.  
> entry_1723: At station 5: colour GREEN or GREY and moved_when_pulled below 7.5: canyon.  

*Why:* The exception takes *canyon* back when this holds: moved_when_pulled below 11. It always holds when the rule applies, so the rule can never be used. The clash is between entry_815 and entry_1723; 907 other entries come between the first and the last.

**Depth 3**

> entry_174: At station 54: colour YELLOW or GREY and fingers_off below 10.5: lotus.  
> entry_1255: At station 76: exception to lotus: fingers_off below 12: not lotus.  
> entry_2172: Station 54 is built like station 76, with an exception: grey cups bear being squeezed harder and grey handles come to no harm when pulled harder.  

*Why:* Station 54 is built like station 76, so what holds at station 76 holds at station 54 too, and no entry calls this an exception. The exception takes *lotus* back when this holds: fingers_off below 12. It always holds when the rule applies, so the rule can never be used. The clash is between entry_174 and entry_1255; 1997 other entries come between the first and the last.

**Depth 4**

> entry_150: At station 92, by way of exception, a case is not called basil if the reference post finds the fingers wrong by more than 8 millimetres.  
> entry_507: At every station, if the reference post finds the fingers wrong by more than 11.5 millimetres, call it willow.  
> entry_870: As for station 94, if from one camera to the other the object shifts by upwards of 27 millimetres and the case is called willow, call it basil.  
> entry_891: Station 94 is built like station 92, except that black cups come to no harm when squeezed harder and blue handles do not survive being pulled harder.  

*Why:* Station 94 is built like station 92, so what holds at station 92 holds at station 94 too, and no entry calls this an exception. By entry_507, *willow* means fingers_off above 11.5. The exception takes *basil* back when this holds: fingers_off above 8. It always holds when the rule applies, so the rule can never be used. The clash is between entry_150 and entry_870; 740 other entries come between the first and the last.

## Never applies

**Depth 1**

> entry_1333: At station 45: drawer and the object slid out of the fingers and colour GREY and cameras_apart below 5.5 and cameras_apart above 8.5: LOOK_CLOSER_AND_RECALIBRATE.  

*Why:* The rule needs cameras_apart below 5.5 and cameras_apart above 8.5 at once, which cannot be. The entry is entry_1333.

**Depth 2**

> entry_969: No matter at which station: once from one camera to the other the object shifts by under 15.5 millimetres, the case gets the name tundra.  
> entry_2409: As for station 16, if the object is a yellow cup and on its way the open hand ran into something and from one camera to the other the object shifts by more than 23 millimetres and it is a case of tundra: put the fingers right at the reference post and take five times as long for every movement.  

*Why:* By entry_969, *tundra* means cameras_apart below 15.5. The rule needs cameras_apart below 15.5 and cameras_apart above 23 at once, which cannot be. The clash is between entry_969 and entry_2409; 1439 other entries come between the first and the last.

**Depth 3**

> entry_69: Where station 12 is concerned, if at the bump the hand was still upwards of 35 millimetres short of the handle, call it elder.  
> entry_1238: At station 27: drawer and touched something on the way to the object and colour RED or BLUE and way_left_when_touched below 30.5 and case of elder: LOOK_CLOSER_AND_RECALIBRATE.  
> entry_1403: Station 27 was made after the pattern of station 12, except that black cups do not survive being squeezed harder and white handles bear being pulled harder.  

*Why:* Station 27 is built like station 12, so what holds at station 12 holds at station 27 too, and no entry calls this an exception. By entry_69, *elder* means way_left_when_touched above 35. The rule needs way_left_when_touched above 35 and way_left_when_touched below 30.5 at once, which cannot be. The clash is between entry_69 and entry_1238; 1333 other entries come between the first and the last.

**Depth 4**

> entry_386: Station 97 is built like station 2. Exceptions: blue cups bear the harder squeeze; blue handles bear the harder pull.  
> entry_832: At station 2: once the places given by the two cameras differ by more than 26 millimetres, the case gets the name basil.  
> entry_1884: Station 68 is built like station 97, with an exception: white cups do not survive being squeezed harder and black cups do not survive being squeezed harder.  
> entry_2078: At station 68: as soon as the object is a drawer, its handle being blue and the open hand hit something before it arrived and the places given by the two cameras differ by under 24.5 millimetres and it is a case of basil, put the fingers right at the reference post and give the drawer a shove inwards and then pull.  

*Why:* Station 68 is built like station 97, which is built like station 2, so what holds at station 2 holds at station 68 too, and no entry calls this an exception. By entry_832, *basil* means cameras_apart above 26. The rule needs cameras_apart above 26 and cameras_apart below 24.5 at once, which cannot be. The clash is between entry_832 and entry_2078; 1691 other entries come between the first and the last.

## Forbidden

**Depth 1**

> entry_622: At station 58, if the object is a drawer, its handle being blue and on its way the open hand ran into something and the error of the fingers at the reference post is less than 9.5 millimetres: use nearly four times the pull, and a grip that goes with it. By the way, blue handles do not survive being pulled harder there.  

*Why:* The rule leads to exactly this plan without asking what the object bears: blue handles break from the harder pull. The entry is entry_622.

**Depth 2**

> entry_729: At station 16: cup and the object slid out of the fingers and colour BLACK and arm_shaking below 1.8: SQUEEZE.  
> entry_1540: At station 16: black cups do not survive being squeezed harder.  

*Why:* The rule leads to exactly this plan without asking what the object bears: black cups break from the harder squeeze. The clash is between entry_729 and entry_1540; 810 other entries come between the first and the last.

**Depth 3**

> entry_271: Station 58 is built like station 46. Exceptions: red cups bear the harder squeeze.  
> entry_305: At station 46: black cups break from the harder squeeze.  
> entry_2169: At station 58: cup and the fingers closed on nothing and colour BLACK and height_on_place below 3.5: SQUEEZE.  

*Why:* Station 58 is built like station 46, so what holds at station 46 holds at station 58 too, and no entry calls this an exception. The rule leads to exactly this plan without asking what the object bears: black cups break from the harder squeeze. The clash is between entry_305 and entry_2169; 1897 other entries come between the first and the last.

**Depth 4**

> entry_155: Where station 76 is concerned, blue handles break when pulled harder.  
> entry_1513: At station 76: cameras_apart above 17: nutmeg.  
> entry_1856: At station 54: drawer and touched something on the way to the object and colour BLUE and case of nutmeg: PULL_HARDER.  
> entry_2172: Station 54 is built like station 76, with an exception: grey cups bear being squeezed harder and grey handles come to no harm when pulled harder.  

*Why:* Station 54 is built like station 76, so what holds at station 76 holds at station 54 too, and no entry calls this an exception. By entry_1513, *nutmeg* means cameras_apart above 17. The rule leads to exactly this plan without asking what the object bears: blue handles break from the harder pull. The clash is between entry_155 and entry_1856; 2016 other entries come between the first and the last.
