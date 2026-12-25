A household robot is given goals. A goal is a rule that says of a kitchen whether it is as it should be. Nothing has been done yet; you are asked about the goals themselves.

The kitchen has these movable things: {things}.
And these places, with the names of their doors and drawers: {places}.

{relations}

What is true of every possible kitchen:
- Two things touch each other, or neither touches the other. The same goes for gaps and centre distances: they are the same from both sides.
- What touches something has a gap of at most 0.1 m to it. What touches the floor is at most 0.02 m high.
- A thing is in at most one place at a time. A thing in a part of a place, such as "drawer, int", is also in the place itself.
- An opening is between 0 and 1, a tilt between 0 and 180, no distance is below 0 and no height below -0.02. The opening of a place without a door named is that of its widest open door; without doors it is 0.
- Between three things, no centre distance is longer than the other two together.
Apart from this, everything is possible, even what a sensible person would not do. For example, a thing can touch several others at once, and it can be in a place whose doors are shut.
