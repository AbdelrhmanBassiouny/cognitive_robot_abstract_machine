"""
The rule that picks which counted cases a video shows, so that nobody picks them by
hand.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from hashlib import sha256

# %% what the rule reads


class Ending(StrEnum):
    """
    How a counted case ended for one method.
    """

    SOLVED = "solved"
    DAMAGED = "damaged"
    OPEN = "open"


@dataclass(kw_only=True, frozen=True)
class CaseEndings:
    """
    One counted case and how it ended for every method.
    """

    case_name: str
    """
    The name of the case, unique among all counted cases.
    """

    task_name: str
    """
    The task the case belongs to.
    """

    ending_by_method: dict[str, Ending]
    """
    The endings by the name of the method.
    """


# %% the rule


class SceneRole(StrEnum):
    """
    Why a case is shown, in the order in which the cases are drawn.
    """

    TYPICAL_SUCCESS = "typical success"
    TYPICAL_FAILURE = "typical failure"
    METHODS_DIFFER = "methods differ"


@dataclass(kw_only=True, frozen=True)
class ChosenScene:
    """
    A case drawn for a role.
    """

    role: SceneRole
    """
    Why it is shown.
    """

    case_name: str
    """
    The name of the case.
    """

    task_name: str
    """
    The task of the case.
    """

    pool_size: int
    """
    From how many cases it was drawn.
    """


@dataclass(kw_only=True, frozen=True)
class SceneRule:
    """
    Draws one case for each :class:`SceneRole` by lot.

    Every counted case is in exactly one pool: solved by both the favoured method and its
    strongest rival, solved by neither, or solved by one of them only.
    """

    favoured_method: str
    """
    The method the experiment is about; the typical failure is always a failure of it.
    """

    strongest_rival: str
    """
    The method it is compared with.
    """

    seed: int
    """
    The seed of the lot.
    """

    def belongs_to_pool(self, *, case: CaseEndings, role: SceneRole) -> bool:
        """
        :param case: A counted case.
        :param role: A role.
        :return: Whether the case can be drawn for that role.
        """
        favoured_solved = case.ending_by_method[self.favoured_method] is Ending.SOLVED
        rival_solved = case.ending_by_method[self.strongest_rival] is Ending.SOLVED
        return {
            SceneRole.TYPICAL_SUCCESS: favoured_solved and rival_solved,
            SceneRole.TYPICAL_FAILURE: not favoured_solved and not rival_solved,
            SceneRole.METHODS_DIFFER: favoured_solved != rival_solved,
        }[role]

    def lot(self, *, case: CaseEndings, role: SceneRole) -> str:
        """
        :param case: A counted case.
        :param role: A role.
        :return: The lot of the case for that role; the smallest one is drawn.
        """
        return sha256(f"{self.seed}|{role}|{case.case_name}".encode()).hexdigest()

    def choose_scenes(self, *, cases: list[CaseEndings]) -> list[ChosenScene]:
        """
        :param cases: All counted cases.
        :return: One scene for each role. The typical failure comes from another task than the
            typical success where there is one, so that more than one task is seen.
        """
        scenes: list[ChosenScene] = []
        for role in SceneRole:
            pool = [
                case for case in cases if self.belongs_to_pool(case=case, role=role)
            ]
            if role is SceneRole.TYPICAL_FAILURE:
                shown_task = scenes[0].task_name
                pool = [case for case in pool if case.task_name != shown_task] or pool
            drawn = min(pool, key=lambda case: self.lot(case=case, role=role))
            scenes.append(
                ChosenScene(
                    role=role,
                    case_name=drawn.case_name,
                    task_name=drawn.task_name,
                    pool_size=len(pool),
                )
            )
        return scenes
