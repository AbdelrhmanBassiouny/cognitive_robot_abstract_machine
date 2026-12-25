"""
The small world every program of this folder asks about: parts made by machines.
"""

from __future__ import annotations

from dataclasses import dataclass

from krrood.symbol_graph.symbol_graph import Symbol

# %% what there is


@dataclass(kw_only=True, eq=False)
class Machine(Symbol):
    """
    A machine that makes parts.
    """

    name: str
    """
    Its name.
    """

    limit: float
    """
    The highest temperature it should run at.
    """

    age: int
    """
    How many years it has been used.
    """


@dataclass(kw_only=True, eq=False)
class Part(Symbol):
    """
    A part that a machine made.
    """

    name: str
    """
    Its name.
    """

    temperature: float
    """
    How hot it was made.
    """

    weight: float
    """
    How heavy it is.
    """

    checked: bool
    """
    Whether somebody has looked at it.
    """

    made_by: Machine
    """
    The machine that made it.
    """

    remark: str | None = None
    """
    What somebody wrote about it.
    """

    @property
    def too_hot(self) -> bool:
        """
        :return: Whether it was made hotter than its machine should run. This is plain
            Python, which a query can call but not look into.
        """
        return self.temperature > self.made_by.limit


@dataclass(kw_only=True, eq=False)
class Alarm(Symbol):
    """
    What a rule concludes about a part.
    """

    part: Part
    """
    The part it is about.
    """

    text: str = "look at it"
    """
    What to do.
    """


# %% one workshop


def make_workshop(*, parts: int, machines: int = 5) -> tuple[list[Machine], list[Part]]:
    """
    :param parts: How many parts.
    :param machines: How many machines.
    :return: The machines and the parts, always the same ones for the same numbers.
    """
    made = [
        Machine(name=f"machine {index}", limit=60.0 + 5 * index, age=index)
        for index in range(machines)
    ]
    return made, [
        Part(
            name=f"part {index}",
            temperature=40.0 + (index * 37) % 50,
            weight=1.0 + (index * 13) % 7,
            checked=index % 3 == 0,
            made_by=made[index % machines],
            remark="scratched" if index % 4 == 0 else None,
        )
        for index in range(parts)
    ]
