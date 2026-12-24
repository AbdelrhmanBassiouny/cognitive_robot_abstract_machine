#!/usr/bin/env python3
"""
Stands in for the command-line client of the language model: gives every kind of
question a fixed answer of the right shape.
"""

from __future__ import annotations

import json
import sys

# %% answers

PYTHON_GOALS = """```python
def meaning_1(end):
    return all(moved(thing=each) < 9 for each in end.things)

def meaning_2(end):
    return any(is_touching(thing=each, other="floor") for each in end.things)
```"""
EQL_GOALS = """```python
def meaning_1(end):
    each = variable(Thing, end.things)
    return for_all(each, moved(thing=each) < 9)

def meaning_2(end):
    each = variable(Thing, end.things)
    return exists(each, is_touching(thing=each, other="floor"))
```"""


def answer(*, told: str) -> str:
    """
    :param told: What the model was told once.
    :return: An answer of the right shape.
    """
    is_eql = "Goals are written in EQL" in told
    if "VERDICT:" in told:
        return "It looks right.\nVERDICT: done"
    if "ASK:" in told:
        return "ASK: 1"
    if "meaning_1(end)" in told:
        return EQL_GOALS if is_eql else PYTHON_GOALS
    if "defines `is_done(end)`" in told:
        goals = EQL_GOALS if is_eql else PYTHON_GOALS
        return goals.replace("meaning_1", "is_done")
    return "MEANINGS\n1. As the words say.\nMEANINGS LEFT\n1. As the words say.\nNOTE\nLook."


if __name__ == "__main__":
    sys.stdin.read()
    system = sys.argv[sys.argv.index("--system-prompt") + 1]
    usage = {"input_tokens": 100, "output_tokens": 10}
    print(json.dumps({"result": answer(told=system), "usage": usage}))
