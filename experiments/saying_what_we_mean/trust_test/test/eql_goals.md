```python
def goal_tidy(end):
    each = variable(Thing, end.things)
    return and_(is_inside(thing=end.thing("cup"), place="cabinet"), _shut(end), for_all(each, tilt(thing=each) < 30))


def _shut(end):
    return opening(place=end.place("cabinet"), door="door") < 0.1


def goal_dry(end):
    each = variable(Thing, end.things)
    return for_all(each, implies(is_touching(thing=each, other="cabinet"), not_(is_touching(thing=each, other="floor"))))


def goal_one_of_two(end):
    cup = end.thing("cup")
    return or_(tilt(thing=cup) > 90, exists(variable(Thing, end.things), tilt(thing=cup) < 10), gap(thing=cup, other=end.thing("plate")) + 0.1 < 0.5)
```
