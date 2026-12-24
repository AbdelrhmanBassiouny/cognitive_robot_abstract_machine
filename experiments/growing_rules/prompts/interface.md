{task}

You answer a program. Each of your replies is exactly one JSON object and nothing else.

To give the condition:
{{"condition": "<the condition>", "reason": "<see below>"}}

If you really cannot know the answer:
{{"does_not_know": "<what is missing>"}}
{look_ups}
In "reason", first say in plain words exactly when your rule applies, limits and numbers included, so that
someone who reads only these words decides every case the same way as your condition. Describe only your
own condition there, not the rule it corrects. Then say in one sentence why the rule is right.

The condition is written in a small language. It looks like Python, but only this is allowed:

- a comparison of an attribute: `case_variable.load > 2.5`, with `==`, `!=`, `<`, `<=`, `>`, `>=`;
- on either side of a comparison, `+`, `-` and `*` of attributes and numbers;
- an allowed value written as the question writes it: `case_variable.colour == Colour.RED`;
- `case_variable.load == None` or `!= None` to ask whether a value is missing; a comparison with a missing
  value is false;
- `and_(a, b, ...)`, `or_(a, b, ...)` and `not_(a)` to join conditions.

Python's own `and`, `or`, `not` and `in`, chained comparisons such as `1 < x < 2`, and calls of anything else
are refused. A refused answer comes back with the reason, and you may answer again as long as tries are left.
