```python
def meaning_1(end):
    cup = end.thing("cup")
    return and_(is_inside(thing=cup, place="cabinet, shelf 1"), height(thing=cup) > 0.5)


def meaning_2(end):
    each = variable(Thing, end.things)
    return exists(each, is_touching(thing=each, other="floor"))


def meaning_3(end):
    each = variable(Thing, end.things)
    return for_all(each, tilt(thing=each) < 30)


def meaning_4(end):
    cup, plate = end.thing("cup"), end.thing("plate")
    return gap(thing=cup, other=plate) < 0.5 * radius(thing=plate)


def meaning_5(end):
    each = variable(Thing, end.things)
    return not_(exists(each, moved(thing=each) > 1.0))


def meaning_7(end):
    return is_touching(thing=end.thing("cup"), other="floor")


def meaning_6(end):
    return or_(
        opening(place=end.place("cabinet"), door="door") < 0.1, end.thing("no such thing")
    )
```
