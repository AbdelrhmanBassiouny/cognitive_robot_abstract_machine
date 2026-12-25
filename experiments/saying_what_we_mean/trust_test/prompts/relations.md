Goals use these relations:

- `end.thing("plate")`, `end.place("oven")`: a thing or a place by its name; `end.things`: all things
- `is_touching(thing=..., other=...)`: whether the thing touches the other; `other` is a thing, a place, or a name such as "floor"
- `is_inside(thing=..., place=...)`: whether all of the thing is inside the place or the named part of it
- `gap(thing=..., other=...)`: the free distance to another thing or place, in metres
- `centre_distance(thing=..., other=...)`: the horizontal distance between the centres of two things, in metres
- `opening(place=..., door="...")`: how far that door or drawer is open, from 0 for shut to 1 for fully open; without `door` the one that is open widest
- `height(thing=...)`: how high its lowest point is above the floor, in metres
- `tilt(thing=...)`: how far it is tipped from the way it stood at the start, in degrees
- `moved(thing=...)`: how far it is from where it was at the start, in metres
- `radius(thing=...)`: half the diagonal of its footprint, in metres; it never changes: {radii}
