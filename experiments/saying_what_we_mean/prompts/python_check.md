You do not see the kitchen after the work. Write down beforehand, as a Python function, when the order counts as carried out. The function will be run on many kitchens, some of them right, some almost right, some wrong.{sentence}

Think briefly. End your answer with exactly one Python code block that defines

    def is_done(start, end) -> bool:

`start` and `end` are the kitchen before and after. Both have `things` and `places` (lists), `thing(name)` and `place(name)`. Things and places have the fields listed above as attributes. The names in `end` are the same as those in the start kitchen you are shown; `touching` may also name "floor" and other furniture. Use only plain Python, no imports except `math`.
