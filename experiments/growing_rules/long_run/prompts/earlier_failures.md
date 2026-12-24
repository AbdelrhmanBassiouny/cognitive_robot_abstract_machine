
Before you answer, you may look up all your earlier failures, also those not shown here. One look-up per reply, at most
{number_of_look_ups} in all; each is again exactly one JSON object:
{{"look_up": "matching_failures", "condition": "<condition>"}} counts what each plan led to in all earlier failures for which the
condition is true, and names the newest of them
{{"look_up": "failure", "number": 3}} shows the failure with that number

The condition is written in a small language. It looks like Python, but only this is allowed:

- a comparison of an attribute: `case_variable.fingers_off > 2.5`, with `==`, `!=`, `<`, `<=`, `>`, `>=`;
- on either side of a comparison, `+`, `-` and `*` of attributes and numbers;
- a named value: `case_variable.colour == Colour.RED`; the names begin with `Colour.`, `Ending.` or `ObjectKind.`;
- `case_variable.moved_when_pushed == None` or `!= None` to ask whether a value is missing; a comparison with a
  missing value is false;
- `and_(a, b, ...)`, `or_(a, b, ...)` and `not_(a)` to join conditions.

`case_variable.number` tells when it was, so you can ask for the failures after a change only.
