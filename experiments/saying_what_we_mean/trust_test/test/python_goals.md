```python
def goal_tidy(end):
    return is_inside(thing=end.thing("cup"), place="cabinet") and _shut(end) and all(tilt(thing=each) < 30 for each in end.things)


def _shut(end):
    return opening(place=end.place("cabinet"), door="door") < 0.1


def goal_airing(end):
    # The door is to stand open
    return opening(place=end.place("cabinet"), door="door") >= 0.5


def goal_within_reach(end):
    cup, plate = end.thing("cup"), end.thing("plate")
    if is_touching(thing=cup, other="floor"):
        return False
    return 0.1 < gap(thing=plate, other=cup) <= 2 * radius(thing=plate) + 0.1


def goal_any_upright(end):
    return any(tilt(thing=each) < 30 for each in end.things if not is_touching(thing=each, other="floor"))


def goal_two_distances(end):
    cup, plate = end.thing("cup"), end.thing("plate")
    return gap(thing=cup, other=plate) < centre_distance(thing=cup, other=plate)


def goal_by_place(end):
    return end.thing("cup").x < 1.0


def goal_of_a_doorless_place(end):
    return opening(place=end.place("table")) <= 0 and not is_touching(thing=end.thing("cup"), other="floor")
```
