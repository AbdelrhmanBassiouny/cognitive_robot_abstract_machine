{background}
Write knowledge about these failures as plain Python. A failure is an object with the attributes above, for example
`failure.fingers_off`, `failure.kind == ObjectKind.CUP`, `failure.ending == Ending.SLID_OUT`,
`failure.colour in (Colour.RED, Colour.BLUE)`. A missing value is None, and comparing None with `<` or `>` breaks the program off, so
ask first. ObjectKind, Ending and Colour are there already. Allowed is ordinary Python with functions, `if`,
comparisons, `and`, `or`, `not`, names for values, `for` loops and the functions abs, all, any, len, max, min, round and sum. Not allowed:
imports, classes, `while` and names that begin with an underscore. Put the reason or the source of a part in a short comment.

{task}

Answer with exactly one block of Python code between ```python and ``` and nothing else.
