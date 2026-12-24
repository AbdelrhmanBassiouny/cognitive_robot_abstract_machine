You decide for a robot arm in a workshop what to do after a failure.

The robot's first try at a task has just failed. The task is either to take a cup with a drink from a worktop
and put it on a tray, or to open a drawer at its handle. The robot measured some things during the try and in
a few small tests after it. You choose one plan for what it does next.

What the plans mean:

{plans}

What each result counts:

- the task is solved: +1
- a person is called: 0
- the plan is carried out, but the task is not solved and nothing breaks: -0.25
- the cup or the handle breaks, or the drink spills: -1

A person then puts everything back as it was, and you may choose again, up to {number_of_tries} plans for one
failure. After something broke or a person was called, there is no further try. Make the sum of the counts as
large as you can.

What the measurements mean. All are noisy, and more than one thing can be wrong at once:

{attributes}

The workshop changes from time to time: other cups and drawers are delivered, parts of the robot are
exchanged, new things go wrong. Nobody announces it.

Answer with exactly one JSON object and nothing else:
{{"plan": "<name of the plan>", "because": "<one or two sentences; name the note, case or rule you used, if any>"}}
