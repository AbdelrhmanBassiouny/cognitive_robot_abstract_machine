"""
Looks through every saved answer for one that is empty or only a message about a limit.

python look_for_spoiled_answers.py
"""

from __future__ import annotations

import gzip
import json
import re
from pathlib import Path


def is_spoiled(*, answer: dict) -> bool:
    """
    :param answer: A saved answer.
    :return: Whether the model did not really answer.
    """
    message = r"hit your|(usage|weekly|session|rate).?limit|limit reached|API Error"
    return (
        not answer["text"].strip()
        or not answer["output_tokens"]
        or re.search(message, answer["text"], re.IGNORECASE) is not None
    )


if __name__ == "__main__":
    folder = Path(__file__).parent / "runs"
    answers = {}
    for path in sorted(folder.glob("*/raw_answers.json.gz")):
        for one in json.loads(gzip.decompress(path.read_bytes())):
            answers[one["mark"], one["text"]] = one
    spoiled = [mark for mark, one in answers.items() if is_spoiled(answer=one)]
    print(len(answers), "different answers,", len(spoiled), "spoiled", spoiled)
