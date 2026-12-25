Before you answer, you may look things up, at most {number_of_look_ups} look-ups in all. Several can go into one reply, which
is then exactly one JSON object {{"look_ups": [<look-ups>]}}. The look-ups:

- {{"look_up": "search", "words": ["red", "slid"]}} shows every entry of all {count} that contains all of these words or parts of words
- {{"look_up": "can_be_true", "condition": "<condition>"}} finds out whether any failure at all could make the condition true, and
  gives an example

A condition is written in a small language: comparisons such as `case_variable.fingers_off > 2.5`,
`case_variable.colour == Colour.RED`, `case_variable.ending == Ending.SLID_OUT` or `case_variable.kind == ObjectKind.CUP`, joined with
`and_(a, b, ...)`, `or_(a, b, ...)` and `not_(a)`. A comparison with a missing value is false.
