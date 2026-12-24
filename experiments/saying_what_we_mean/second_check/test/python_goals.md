```python
def meaning_1(end):
    cup = end.thing("cup")
    return is_inside(thing=cup, place="cabinet, shelf 1") and height(thing=cup) > 0.5


def meaning_2(end):
    return any(is_touching(thing=each, other="floor") for each in end.things)


def meaning_3(end):
    return all(tilt(thing=each) < 30 for each in end.things)


def meaning_4(end):
    cup, plate = end.thing("cup"), end.thing("plate")
    return gap(thing=cup, other=plate) < 0.5 * radius(thing=plate)


def meaning_5(end):
    return not any(moved(thing=each) > 1.0 for each in end.things)


def meaning_7(end):
    return is_touching(thing=end.thing("cup"), other="floor")


def meaning_6(end):
    return opening(place=end.place("cabinet"), door="door") < 0.1 or end.thing("no such thing")
```
