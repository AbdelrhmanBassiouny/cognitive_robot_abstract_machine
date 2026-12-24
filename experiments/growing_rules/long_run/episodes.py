"""
What the robot did about its failures.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field

from failures import Failure, Outcome, Plan

# %% what happened


@dataclass(kw_only=True)
class Trial:
    """
    One plan that was carried out.
    """

    plan: Plan
    """
    The plan.
    """

    outcome: Outcome
    """
    What came of it.
    """


@dataclass(kw_only=True)
class Episode:
    """
    A failure and everything the robot did about it.
    """

    failure: Failure
    """
    What the robot measured.
    """

    trials: list[Trial] = field(default_factory=list)
    """
    The plans in the order they were chosen.
    """

    number_of_tries: int = 3
    """
    How many plans may be chosen for one failure.
    """

    @property
    def is_over(self) -> bool:
        """
        Whether nothing more can be chosen.
        """
        return len(self.trials) == self.number_of_tries or any(
            trial.outcome is not Outcome.NOT_SOLVED for trial in self.trials
        )

    @property
    def points(self) -> float:
        """
        What everything together counts.
        """
        return sum(trial.outcome.value for trial in self.trials)

    @property
    def tried(self) -> str:
        """
        The plans and what came of them, in words.
        """
        return "; ".join(
            f"{trial.plan.name}: {trial.outcome.words}" for trial in self.trials
        )

    @property
    def text(self) -> str:
        """
        The episode in words for a language model.
        """
        return f"{json.dumps(self.failure.known)}\nTried: {self.tried or 'nothing yet'}"
