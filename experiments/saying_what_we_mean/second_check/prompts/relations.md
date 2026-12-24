A goal does not read these facts directly. It uses relations, which are ready to call, always with the names of their parameters:

- `end.thing("plate")`, `end.place("oven")`: a thing or a place by its name; `end.things`: all things
- `is_touching(thing=..., other=...)`: whether the thing touches the other; `other` is a thing, a place, or a name such as "floor" or "another counter (3)"
- `is_inside(thing=..., place=...)`: whether all of the thing is inside; `place` is a place, or the name of one part of it such as "sink, basin"
- `gap(thing=..., other=...)`: the free distance to another thing or place, box to box, in metres
- `centre_distance(thing=..., other=...)`: the horizontal distance between the centres of two things, in metres
- `opening(place=..., door="...")`: how far that door or drawer is open, from 0 for shut to 1 for fully open; without `door` it is the one that is open widest, and 0 if there is none
- `height(thing=...)`: how high its lowest point is above the floor, in metres
- `tilt(thing=...)`: how far it is tipped from the way it stood at the start, in degrees
- `moved(thing=...)`: how far it is from where it was at the start, in metres
- `radius(thing=...)`: half the diagonal of its footprint, in metres

The names in the end kitchen are the same as those in the kitchen at the start that you are shown. The numbers can be compared and calculated with, for example `gap(thing=a, other=b) < 0.5 * radius(thing=b)`.
