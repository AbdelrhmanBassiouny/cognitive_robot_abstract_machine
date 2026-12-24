Goals are written in EQL, a query language inside Python: a function that returns one EQL condition. Combine relations with `and_(...)`, `or_(...)`, `not_(...)`, `implies(a, b)`, `for_all(variable, condition)` and `exists(variable, condition)`; never with Python's `and`, `or`, `not`, `all` or `any`, which do not work on conditions. `variable(Thing, end.things)` stands for any one thing. Use a new variable for each `for_all` or `exists`. No imports. A small example, for another order:

```python
def is_done(end):
    spoon = end.thing("spoon")
    each = variable(Thing, end.things)
    return and_(
        is_inside(thing=spoon, place="drawer, int"),
        opening(place=end.place("drawer"), door="drawer joint") < 0.3,
        for_all(each, not_(is_touching(thing=each, other="floor"))),
    )
```
