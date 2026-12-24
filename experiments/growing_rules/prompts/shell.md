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

What the measurements mean:

{attributes}
