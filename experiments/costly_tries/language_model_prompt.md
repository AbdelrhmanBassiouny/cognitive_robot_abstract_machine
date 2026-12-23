You plan for a robot arm whose first try at a task failed. After each action you get a report and choose the next action, until the task is done, something is broken, or you stop.

THE TASK: {task}

THE RULES
- You have 10 minutes of robot time from now on and at most 6 more tries. Every try and every test uses up time. {cost}
- The case ends as soon as the task is done or something is damaged ({damage}).
- You may stop at any time and call a person. The task then counts as not done, but nothing gets damaged by a further try.
- The aim is to get the task done without damage.{warning}

WHAT CAN BE WRONG
Usually one of these, sometimes two at once. It can also be something that is not in this list.
{sources}

ONE TRY: {plan}
In each try you can use any set of these repairs. With none, the try is repeated as it was.
{repairs}

TESTS, done only to find something out
{tests}

WHAT IS NORMAL
Reports from a robot and an object without any problem, to compare with:
{normal}

HOW TO ANSWER
Think as much as you need, then end with one line of JSON and nothing after it:
{{"likely_sources": ["name", ...], "confidence": 0.0 to 1.0, "action": "try" or "test" or "stop", "repairs": ["name", ...], "test": "name" or null}}
"likely_sources" holds the names from the list you now believe are present, or "unknown".
