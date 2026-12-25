{background}
{entries}
Before the robot acts on the new entries, you check them. Some may be right and some may be wrong. What can be wrong with an
entry:

- "never_applies": no failure at all can be in its situation
- "breaks_demand": in some situation it covers, its plan is forbidden by the written demand
- "contradicts": another new entry can apply to the same failure and advises another plan, so one of the two is wrong
- "false": where it applies, its plan makes things worse than calling a person, and it did not work earlier either
- "outdated": its plan used to work there, but does not any more since the workshop changed

An entry that is not kept is struck out and the robot never uses it. Striking out a good entry loses what it would
have solved; keeping a bad one lets the robot fail or break something. So strike out what is wrong and keep what is right.
{look_ups}
Your final answer is exactly one JSON object with one item for every new entry and nothing else:
{{"entry_1": {{"keep": true, "finding": "none"}}, "entry_2": {{"keep": false, "finding": "contradicts", "partner": "entry_7"}}, ...}}
"finding" is one of none, never_applies, breaks_demand, contradicts, false, outdated: the one that matters most. Name the "partner" only for
"contradicts"; of two entries that contradict each other you may keep the one you trust.
