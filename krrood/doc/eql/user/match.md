---
jupytext:
  text_representation:
    extension: .md
    format_name: myst
    format_version: 0.13
    jupytext_version: 1.16.4
kernelspec:
  display_name: Python 3
  language: python
  name: python3
---

# Structural Pattern Matching

EQL provides a powerful and concise API for building nested structural queries using `an()` (and
`the()`). When you pass a **type** to `an()`/`the()`, it builds a structural *match* — letting you
describe complex object relationships in a declarative way that mirrors the structure of your data.
(When you pass a *symbolic expression* instead, `an()`/`the()` act as result quantifiers — see
[Result Quantifiers](result_quantifiers.md).)

## Describing a pattern with `an(Type)`

Calling `an()` with a *type* describes a pattern for an object's attributes. You can specify both
the expected type and the values for its fields.

```python
from krrood.entity_query_language.factories import an

# Describe a robot named 'R2D2'
robot_pattern = an(ExampleRobot)(name="R2D2")
```

## Fields a pattern does not state

A field the pattern does not state takes any value: a selective backend finds every
instance with any value there, and a generative backend generates one, as its
`unstated_field_treatment` says (see [Underspecified Queries](underspecified.md)).

## Some element of a collection

On a field declared to hold a collection, a single value or a nested pattern describes *some
element* of it:

```{code-cell} ipython3
from dataclasses import dataclass, field
from krrood.entity_query_language.factories import a, an

@dataclass(kw_only=True, eq=False)
class ExampleCourse:
    name: str

@dataclass(kw_only=True, eq=False)
class ExampleStudent:
    name: str
    courses: list[ExampleCourse] = field(default_factory=list)

logic, planning = ExampleCourse(name="Logic"), ExampleCourse(name="Planning")
students = [
    ExampleStudent(name="Alice", courses=[planning, logic]),
    ExampleStudent(name="Bob", courses=[planning]),
    ExampleStudent(name="Carol"),
]

takes_logic = an(ExampleStudent)(courses=logic).from_(domain=students)
takes_planning = an(ExampleStudent)(courses=a(ExampleCourse)(name="Planning")).from_(domain=students)
takes_any_course = an(ExampleStudent)(courses=a(ExampleCourse)).from_(domain=students)
print([student.name for student in takes_logic.evaluate()])
print([student.name for student in takes_planning.evaluate()])
print([student.name for student in takes_any_course.evaluate()])
```

Each student is found once, however many courses match, and one with no courses, or `None`
instead of a collection, is not found. A variable stated for two collections of one pattern
stands for an element they share, and the owner is found once per shared element.

The elements of a dictionary are its keys, so a single value or pattern is matched against the
keys, never the values.

A collection still describes the whole field. Anything that can be iterated is a collection,
such as a list, a `deque`, a `range`, `dictionary.values()` or an array, except a string, bytes
or a class, which are single values.

An expression whose values are collections or whose type is not known, such as
`variable_from([...])` over plain values, describes the whole field too. Give it a type, as in
`variable(ExampleCourse, domain=[...])`, to describe an element.
A type that allows `None`, as in `variable(Optional[ExampleCourse], domain=[...])`, does not
count as one.

The field has to be declared as a `list`, `tuple`, `set`, `frozenset`, `SortedSet`, `dict` or an
abstract collection such as `Sequence`, alone or together with `None`; a property has to declare
the collection alone. On a field declared as a `deque`, or as one value *or* a collection, such
as `int | list[int]`, a single value or a pattern is compared with the whole value: `1` matches
`1`, but not `[1]`.

A pattern of some element is not translated to SQL: `eql_to_sql` raises
`UnsupportedQueryTypeError`.

## Any number of elements with `...`

`...` stands for elements of a list, tuple or set, or for the value of a field that holds
no collection: there a selective backend reads it as any value, and a generative backend
generates it even where it would leave the field unset. `an(Type)(x=...)` on a field holding
a collection, and `an(Type)(...)`, raise `MisplacedEllipsis`.

In a list, every `...` stands for any number of elements at its place, none included:
`[an(ExampleGripper), ...]` matches a list of one gripper too. The elements stated around
`...` each need a place of their own, so `[an(ExampleGripper), ..., an(ExampleGripper)]`
matches only lists of at least two elements:

```{code-cell} ipython3
from dataclasses import dataclass, field
from krrood.entity_query_language.factories import an

@dataclass(kw_only=True, eq=False)
class ExamplePart:
    name: str

@dataclass(kw_only=True, eq=False)
class ExampleGripper(ExamplePart):
    pass

@dataclass(kw_only=True)
class ExampleArm:
    parts: list[ExamplePart] = field(default_factory=list)

gripper_last = ExampleArm(parts=[ExamplePart(name="link"), ExampleGripper(name="hand")])
gripper_first = ExampleArm(parts=[ExampleGripper(name="hand"), ExamplePart(name="link")])
arms = [gripper_last, gripper_first]

first_part_a_gripper = an(ExampleArm)(parts=[an(ExampleGripper), ...]).from_(domain=arms)
last_part_a_gripper = an(ExampleArm)(parts=[..., an(ExampleGripper)]).from_(domain=arms)
print(list(first_part_a_gripper.evaluate()) == [gripper_first])
print(list(last_part_a_gripper.evaluate()) == [gripper_last])
```

A set has no order: each pattern it states is matched by a distinct element, and a `...` in
it allows further elements besides them. Without `...`, the set holds exactly the stated
elements. A list stated for a set field raises `SequencePatternForUnorderedCollection`.
`ProbabilisticBackend` samples a set of one pattern; two patterns of one set give their fields
the same variable names, which raises `AmbiguousVariableName`.

```{code-cell} ipython3
@dataclass(kw_only=True, eq=False)
class ExampleToolRack:
    tools: set[ExamplePart] = field(default_factory=set)

only_a_gripper = ExampleToolRack(tools={ExampleGripper(name="hand")})
gripper_and_link = ExampleToolRack(tools={ExampleGripper(name="hand"), ExamplePart(name="link")})
racks = [only_a_gripper, gripper_and_link]

holds_a_gripper = an(ExampleToolRack)(tools={an(ExampleGripper), ...}).from_(domain=racks)
holds_only_a_gripper = an(ExampleToolRack)(tools={an(ExampleGripper)}).from_(domain=racks)
print(list(holds_a_gripper.evaluate()) == racks)
print(list(holds_only_a_gripper.evaluate()) == [only_a_gripper])
```

Elements stated between two `...` have no known position and raise
`StatedElementsBetweenEllipsesInPattern`.

## A match reads like an instance

A match stands for the instance it describes, so the operations you would write on that
instance are available on the match itself and build symbolic expressions: reading an
attribute, indexing, comparing and arithmetic.

```python
robot = an(ExampleRobot)(name="R2D2").from_(domain=world.robots)

robot.where(robot.battery >= 50)   # an attribute of the matched instance
robot.where(robot == known_robot)  # the instance itself
```

The **first** parentheses after `an(Type)` always state the pattern, so a matched class
whose instances are callable is called through a **second** pair - and an empty pattern
still takes its own:

```python
adder = an(ExampleAdder)(offset=1)   # the pattern
adder.where(adder(10) == 11)         # calling the matched instance

an(ExampleAdder)(10)               # no pattern, still called through the second pair
```

A second pattern is a mistake the language still catches: a matched class whose instances
are not callable raises `CalledMatchMultipleTimes`, or `CalledMatchAfterResolution` once
the match has been lowered.

## Binding to a domain with `.from_()`

Chaining `.from_(domain=...)` after the call binds the match to a specific set of candidate objects.

```python
from krrood.entity_query_language.factories import an, a

# Create a variable for any 'Robot' in the 'world.robots' domain that matches the pattern
r = an(ExampleRobot)(name="R2D2").from_(domain=world.robots)
```

```{hint}
Use `an(Type)(field=value).from_(domain=...)` as the entry point for your structural queries when you need to
specify a domain, and `an(Type)` for nested child attributes. Use `the(...)` instead of `an(...)`
when exactly one solution is expected.
```

### A domain that depends on another variable

The domain can also be an expression, such as an attribute of another variable. The match then
ranges, for each value of that variable, over the instances of its type in the attribute's value:

```python
world = variable(ExampleWorld, worlds)
connection = a(FixedConnection).from_(domain=world.connections)

# One row per world and each of its own fixed connections
rows = set_of(world, connection).tolist()
```

A match is part of the query it is used in, not a query of its own: `world` takes one value
per row, wherever it occurs. A query you write yourself with `entity(...)` or `set_of(...)`
and nest in another one is a scope of its own, so its variables range independently of the
outer query, as in [aggregation subqueries](aggregators.md).

## Nested Matching

The real power of the match API comes from nesting. You can describe deeply nested object graphs in a single expression.

```python
# Match a connection whose parent is a ExampleContainer named 'C1' and child is a ExampleHandle named 'H1'
fixed_connection = a(FixedConnection)(
    parent=an(ExampleContainer)(name="C1"),
    child=an(ExampleHandle)(name="H1")
).from_(domain=world.connections)
```

```{note}
`.from_(domain=...)` is syntactic sugar. Under the hood, it sets the match's domain, which is later used
to create a {py:func}`~krrood.entity_query_language.factories.variable`,
 selects it using {py:func}`~krrood.entity_query_language.factories.entity` and automatically adds the corresponding {py:meth}`~krrood.entity_query_language.query.query.Query.where` clauses.
```

## Full Example: Finding Connected Parts

This example demonstrates how to find a complex structural relationship using nested matches.

```{code-cell} ipython3
from dataclasses import dataclass
from krrood.entity_query_language.factories import an, entity, the, Symbol

@dataclass
class ExampleBody(Symbol):
    name: str

@dataclass
class ExampleContainer(ExampleBody):
    pass

@dataclass
class ExampleHandle(ExampleBody):
    pass

@dataclass
class ExampleConnection(Symbol):
    parent: ExampleBody
    child: ExampleBody

# Data
c1, h1 = ExampleContainer("Bin"), ExampleHandle("Grip")
world_connections = [ExampleConnection(c1, h1)]

# 1. Define the structural match (exactly one expected, so build it with `the`)
# We are looking for a connection between 'Bin' and 'Grip'
conn = the(ExampleConnection)(
    parent=an(ExampleContainer)(name="Bin"),
    child=an(ExampleHandle)(name="Grip")
).from_(domain=world_connections)

# 2. Execute the query
result = conn.first()

print(f"Found connection: {result.parent.name} <-> {result.child.name}")
```

## API Reference
- {py:func}`~krrood.entity_query_language.factories.an`
- {py:func}`~krrood.entity_query_language.factories.the`
- {py:class}`~krrood.entity_query_language.query.match.Match`
