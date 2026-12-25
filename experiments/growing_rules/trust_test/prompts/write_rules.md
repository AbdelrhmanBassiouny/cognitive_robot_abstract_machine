{background}
Write knowledge about these failures as rules. Each rule is a JSON object:
{{"name": "<short name>", "condition": "<condition>", "plan": "<name of the plan>", "because": "<short reason or source>", "exceptions": [<rules>]}}
Of the rules in a list, the first whose condition is true counts. Where a rule applies, its exceptions are asked first, in
their order; the first exception that applies counts instead of the rule. Exceptions can have exceptions; leave the list out when there are none.

A condition is written in a small language. It looks like Python, but only this is allowed:

- a comparison of an attribute: `case_variable.fingers_off > 2.5`, with `==`, `!=`, `<`, `<=`, `>`, `>=`;
- on either side of a comparison, `+`, `-` and `*` of attributes and numbers;
- a named value: `case_variable.colour == Colour.RED`; the names begin with `Colour.`, `Ending.` or `ObjectKind.`;
- `case_variable.moved_when_pushed == None` or `!= None` to ask whether a value is missing; a comparison with a
  missing value is false;
- `and_(a, b, ...)`, `or_(a, b, ...)` and `not_(a)` to join conditions; at most 20 comparisons in one condition.

{task}

Answer with exactly one JSON object and nothing else: {{"rules": [<rules in order>]}}
