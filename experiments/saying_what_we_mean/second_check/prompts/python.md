Goals are written in plain Python: a function that returns True or False. Combine relations with `and`, `or`, `not`, `all(...)` and `any(...)`. No imports except `math`. A small example, for another order:

```python
def is_done(end):
    spoon = end.thing("spoon")
    return (
        is_inside(thing=spoon, place="drawer, int")
        and opening(place=end.place("drawer"), door="drawer joint") < 0.3
        and all(not is_touching(thing=each, other="floor") for each in end.things)
    )
```
