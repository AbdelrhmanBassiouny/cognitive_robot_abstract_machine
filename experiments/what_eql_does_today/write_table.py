"""
Write the table of abilities for readers, from ``abilities.json`` and the recorded runs.

python write_table.py > abilities.md
"""

from __future__ import annotations

import json
from pathlib import Path

from typing_extensions import Any

HERE = Path(__file__).resolve().parent

# %% pieces of text


def _speed_text(*, names: str, speed: dict[str, dict[str, Any]]) -> str:
    """
    :param names: The measurements that belong to an ability.
    :param speed: What was measured.
    :return: The seconds at each size.
    """
    return "; ".join(
        f"{name.replace('_', ' ')}: "
        + ", ".join(
            f"{int(size):,} → {_seconds(measured=measured)}"
            for size, measured in speed[name].items()
        )
        for name in names.split()
    )


def _seconds(*, measured: Any) -> str:
    """
    :param measured: The seconds with EQL and in plain Python, or why there are none.
    :return: The seconds with EQL.
    """
    if isinstance(measured, str):
        return "stops" if "Error" in measured else measured
    return f"{measured['EQL']:g} s"


def _limit_text(*, limit: dict[str, str]) -> str:
    """
    :param limit: A limit.
    :return: Its row.
    """
    program = f"`{limit['program']}`" if limit["program"] else ""
    return (
        f"| `{limit['id']}` | {limit['limit']}. {limit['note']} | {limit['kind']} | {program} | "
        f"{limit['repaired_by'] or 'open'} | {limit['how_sure']} |"
    )


# %% the tables


def main() -> None:
    """
    Writes both tables.
    """
    table = json.loads((HERE / "abilities.json").read_text())
    speed = json.loads((HERE / "speed.json").read_text())
    print("# What EQL and its rules can do today\n")
    print(
        "Written by `write_table.py` from `abilities.json`. Every program named here is "
        "in `programs/`, and what came out of it is in `results/`. "
        "**Unmerged** means that it does not run on the main branch.\n"
    )
    groups = dict.fromkeys(ability["group"] for ability in table["abilities"])
    for group in groups:
        print(f"## {group.split(' ', 1)[1].capitalize()}\n")
        print(
            "| ability | with | verdict | smallest program | limits | to write | speed |"
        )
        print("| --- | --- | --- | --- | --- | --- | --- |")
        for ability in table["abilities"]:
            if ability["group"] != group:
                continue
            unmerged = "unmerged" in ability["ran_on"]
            program = f"`{ability['programs'][0]}`" if ability["programs"] else "none"
            print(
                f"| **{ability['id']}**: {ability['ability']}. {ability['note']} "
                f"| {ability['engine']} "
                f"| **{ability['verdict']}**{', unmerged' if unmerged else ''} "
                f"| {program} "
                f"| {', '.join(f'`{one}`' for one in ability['limits'])} "
                f"| {ability['extra_to_write']} "
                f"| {_speed_text(names=ability['speed'], speed=speed)} |"
            )
        print()
    print("## The limits\n")
    print("| id | what happens | kind | program | repaired by | how sure |")
    print("| --- | --- | --- | --- | --- | --- |")
    for limit in table["limits"]:
        print(_limit_text(limit=limit))


if __name__ == "__main__":
    main()
