"""
Run one small program and print what it shows as JSON.
"""

from __future__ import annotations

import importlib
import json
import sys
from time import perf_counter

from showing import Shown


def main(*, module: str, program: str) -> None:
    """
    :param module: The file in ``programs`` the program is in.
    :param program: The name of the function.
    """
    function = vars(importlib.import_module(f"programs.{module}"))[program]
    started = perf_counter()
    shown: Shown = function()
    print(
        json.dumps(
            {
                "as_expected": shown.as_expected,
                "should_be": repr(shown.should_be),
                "came_out": repr(shown.came_out),
                "detail": None if shown.detail is None else repr(shown.detail),
                "judged": shown.judged_right is not None,
                "seconds": round(perf_counter() - started, 3),
            }
        )
    )


if __name__ == "__main__":
    main(module=sys.argv[1], program=sys.argv[2])
