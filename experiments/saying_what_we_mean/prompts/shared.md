A person gave a household robot an order. The robot worked and then stopped. Your job is to find out whether the kitchen is now as the person wanted it. Judge the kitchen as it is, not how it came about. The robot's arm is out of the way.

What is known about a kitchen is one line for every movable thing and every place the order is about.

A thing has:
- name
- x, y: where its centre is, in metres
- height_above_floor: how high its lowest point is, in metres
- radius: half the diagonal of its footprint, in metres
- tilt: how far it is tipped from the way it stood at the start, in degrees (180 is upside down)
- touching: names of the things and places it touches
- inside: names of the enclosed places all of it is in, such as "sink, basin" or "fridge, freezer shelf 1 from the top"
- gap_to: by name, the free distance to each other thing and place, box to box, in metres
- centre_distance_to: by name, the horizontal distance from its centre to that of each other thing, in metres
- moved: how far it is from where it was at the start, in metres

A place has:
- name
- openings: by the name of a door or drawer, how far it is open, from 0 for shut to 1 for fully open
