"""
The true facts about a period of the workshop, in words, for the control that is told
everything a memory could hold.
"""

from __future__ import annotations

from dataclasses import dataclass

from cases import Task
from solutions import RunPrompt
from workshop import Period, Strength

# %% the facts


@dataclass(kw_only=True)
class WorkshopFacts:
    """
    What a person who built the workshop would tell about its last period.
    """

    period: Period
    """
    The period.
    """

    def name_colours(self, *, task: Task, strength: Strength) -> str:
        """
        :param task: A task.
        :param strength: How strong the objects are.
        :return: The names of the colours that are this strong, in the order of the
            alphabet.
        """
        return ", ".join(
            sorted(
                colour.name
                for colour, found in self.period.strengths[task].items()
                if found is strength
            )
        )

    @property
    def text(self) -> str:
        """
        The facts and the hints for each measurement.
        """
        return RunPrompt.LAST_PERIOD.text.format(
            shiny=self.period.shiny.name,
            **{
                f"{strength.name.lower()}_{task.value}s": self.name_colours(
                    task=task, strength=strength
                )
                for task in Task
                for strength in Strength
            },
        )
