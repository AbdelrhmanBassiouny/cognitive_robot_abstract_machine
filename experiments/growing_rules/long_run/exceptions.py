"""
What can go wrong in the long run.
"""

from __future__ import annotations

from dataclasses import dataclass

from failures import Outcome, Plan
from krrood.exceptions import DataclassException


@dataclass(kw_only=True)
class RedrawnEndingDiffersError(DataclassException):
    """
    Raised when a plan that is simulated again ends differently than it was counted, so
    that its film would show something that did not happen.
    """

    failure_name: str
    """
    The failure.
    """

    plan: Plan
    """
    The plan.
    """

    counted: Outcome
    """
    How it ended when it was counted.
    """

    found: Outcome
    """
    How it ended now.
    """

    def error_message(self) -> str:
        return (
            f"{self.plan.name} for {self.failure_name} was counted as "
            f"{self.counted.name} and now ends as {self.found.name}"
        )

    def suggest_correction(self) -> str:
        return "use the versions of the code and of the simulator that made the world"


@dataclass(kw_only=True)
class CannotRunError(DataclassException):
    """
    Raised when a solution is to run that is only worked out from a finished world.
    """

    solution_name: str
    """
    The solution.
    """

    def error_message(self) -> str:
        return f"{self.solution_name} takes no decisions in a run"

    def suggest_correction(self) -> str:
        return "store it with room.py --store-best-possible"
