You write entries as rules for a rule engine. Each entry is one JSON object on a line of its own that begins with its number:

{{"entry": 12, "station": 7, "rules": [{{"when": "and_(case_variable.kind == ObjectKind.CUP, case_variable.ending == Ending.SLID_OUT, or_(case_variable.colour == Colour.WHITE, case_variable.colour == Colour.RED), case_variable.fingers_off > 6, case_variable.willow == True)", "conclude": "plan", "value": "RECALIBRATE"}}]}}

What a rule concludes:

- `"conclude": "plan", "value": "<name of the plan>"` for a rule that leads to a plan;
- `"conclude": "<name>", "value": true` for a rule that gives a name, and `"value": false` for an exception that takes the name back;
- `"conclude": "bears_harder", "value": true` or `false` for what objects bear.

Where it holds: `"station": 7` for one station, `"station": 12, "built_like": 7` for an entry that says that station 12 is built like station 7, `"station": null` for all stations. What an entry with
`built_like` concludes is an exception to station 7; without one its list of rules is empty.

What a condition can ask: the attributes above as `case_variable.<name>`, a name as `case_variable.willow == True`, and `case_variable.bears_harder == True` or `== False` when the entry itself asks what the object is known
to bear. A comparison with a missing value is false, so nothing has to be asked first.

The program can read comparisons with `==`, `!=`, `<`, `<=`, `>` and `>=` of an attribute with a number or a named value (the names begin with `ObjectKind.`, `Ending.` or `Colour.`), joined with `and_(a, b, ...)`,
`or_(a, b, ...)` and `not_(a)`. It cannot read `and`, `or`, `not` or `in`.

Answer with one such line for each entry and nothing else.
