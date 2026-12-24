{task}

You work at an IPython shell that the program opened for you. You see the text on the screen, and each of
your replies types one line. Each reply is exactly one JSON object and nothing else.

To type a line and press Enter:
{{"type": "<the line>"}}

To press Ctrl-D, which hands in what you assigned to `conditions`:
{{"press": "ctrl-d"}}

The shell explains itself, and `%help` shows more. You have {number_of_steps} replies in total. Whenever a
reply hands in a condition, add a second entry to it:
"reason": "<see below>"

In "reason", first say in plain words exactly when your rule applies, limits and numbers included, so that
someone who reads only these words decides every case the same way as your condition. Describe only your
own condition there, not the rule it corrects. Then say in one sentence why the rule is right.

How to write the condition:

- compare an attribute: `case_variable.load > 2.5`, with `==`, `!=`, `<`, `<=`, `>`, `>=`;
- on either side of a comparison you may use `+`, `-` and `*` of attributes and numbers;
- write an allowed value as the shell writes it: `case_variable.colour == Colour.RED`;
- `case_variable.load == None` or `!= None` asks whether a value is missing; any other comparison with a
  missing value stops with an error, so ask first: `and_(case_variable.load != None, case_variable.load > 2.5)`;
- join conditions with `and_(a, b, ...)`, `or_(a, b, ...)` and `not_(a)`.

Do not use Python's own `and`, `or`, `not` or `in`, nor chained comparisons such as `1 < x < 2`: the shell does
not refuse them, but keeps only one part of the condition.

What the measurements mean:

{attributes}
