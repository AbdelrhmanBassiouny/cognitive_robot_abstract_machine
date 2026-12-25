You write entries as plain Python that a program runs and also takes apart. Each entry is one function with its number. The line above it says where it holds:

@at_station(7)
def entry_12(failure):
    if failure.kind == ObjectKind.CUP and failure.ending == Ending.SLID_OUT and failure.colour in (Colour.WHITE, Colour.RED) and failure.fingers_off > 6 and willow(failure):
        yield 'plan', 'RECALIBRATE'

What a function yields:

- `yield 'plan', '<name of the plan>'` for a rule that leads to a plan;
- `yield '<name>', True` for a rule that gives a name, and `yield '<name>', False` for an exception that takes the name back;
- `yield 'bears_harder', True` or `yield 'bears_harder', False` for what objects bear.

Where it holds: `@at_station(7)` for one station, `@at_station(12, built_like=7)` for an entry that says that station 12 is built like station 7, `@everywhere` for all stations. What an entry
with `built_like` yields is an exception to station 7; without one the function has only `return` and `yield` below it.

What a function can ask: the attributes above as `failure.<name>`, a name as `willow(failure)`, and `bears_harder(failure)` or `bears_harder(failure) is False` when the entry itself asks what the object is known to bear.
A missing value is None, and comparing None with `<` or `>` breaks the program off, so ask `failure.arm_shaking is not None and failure.arm_shaking > 3` for every measurement that can be missing; only
cameras_apart and fingers_off are never missing. ObjectKind, Ending and Colour are there already.

The program can read `if`, `elif`, `else`, `return`, `and`, `or`, `not`, comparisons with a number or a named value, `in` with a tuple, and names for values inside a function.
It cannot read functions of your own, loops, imports or anything outside of the functions.

Answer with exactly one block of Python code between ```python and ``` and nothing else.
