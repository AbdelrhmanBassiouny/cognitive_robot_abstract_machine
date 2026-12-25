"""
Counts how often two ways of answering the same question differ.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from typing_extensions import Any


@dataclass(kw_only=True)
class Comparison:
    """
    What was asked of the rule engine and read in plain Python as well.
    """

    about: str
    """
    What the answers are about.
    """

    most_examples: int = 5
    """
    How many differences to keep in full.
    """

    asked: int = 0
    """
    How many answers were compared.
    """

    different: int = 0
    """
    How many of them differ.
    """

    examples: list[dict[str, str]] = field(default_factory=list)
    """
    The first differences.
    """

    def compare(self, *, engine: Any, plain: Any, question: Any) -> None:
        """
        :param engine: One answer.
        :param plain: The other.
        :param question: What was asked.
        """
        self.asked += 1
        if engine == plain:
            return
        self.different += 1
        if len(self.examples) < self.most_examples:
            self.examples.append(
                {"question": str(question), "engine": str(engine), "plain": str(plain)}
            )

    def join(self, *, other: Comparison) -> None:
        """
        :param other: A comparison about the same, which is added to this one.
        """
        self.asked += other.asked
        self.different += other.different
        self.examples = (self.examples + other.examples)[: self.most_examples]
