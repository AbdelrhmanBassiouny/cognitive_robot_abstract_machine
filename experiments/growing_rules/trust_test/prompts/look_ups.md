Before you answer, you may look things up, at most {number_of_look_ups} look-ups in all. Several can go into one reply, which
is then exactly one JSON object {{"look_ups": [<look-ups>]}}. The look-ups:

- {{"look_up": "matching_failures", "condition": "<condition>"}} counts what each plan led to in all earlier failures for
  which the condition is true, and names the newest of them
- {{"look_up": "failure", "number": 3}} shows the earlier failure with that number
- {{"look_up": "can_be_true", "condition": "<condition>"}} finds out whether any failure at all, met or not, could make the
  condition true, and gives an example
{more}
A condition is written in a small language. It looks like Python, but only this is allowed:

- a comparison of an attribute: `case_variable.fingers_off > 2.5`, with `==`, `!=`, `<`, `<=`, `>`, `>=`;
- a named value: `case_variable.colour == Colour.RED`; the names begin with `Colour.`, `Ending.` or `ObjectKind.`;
- `case_variable.moved_when_pushed == None` or `!= None` to ask whether a value is missing; a comparison with a
  missing value is false;
- `and_(a, b, ...)`, `or_(a, b, ...)` and `not_(a)` to join conditions.

`case_variable.number` tells when it was, so you can ask for the newest failures only.
