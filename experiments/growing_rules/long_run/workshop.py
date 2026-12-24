"""The workshop the robot works in, which changes while the failures come in.

Nothing here is ever told to a solution. Everything a solution can know is in
:class:`failures.Failure` and in the outcomes of its own tries.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from enum import Enum

import numpy as np

from cases import Case, Problem, Source, Task
from failures import Colour

# %% what is delivered and what the robot is built of


class Strength(Enum):
    """How much force the objects of a colour bear, as a range in newtons for
    cups and one for handles."""

    WEAK = ((12.0, 20.0), (45.0, 75.0))
    """Breaks when the robot squeezes a cup or pulls a handle harder."""

    MIDDLING = ((33.0, 37.0), (120.0, 135.0))
    """Bears the first grip motor and pull, but not the stronger second ones."""

    STRONG = ((48.0, 70.0), (170.0, 222.0))
    """Bears everything the robot does on purpose."""


@dataclass(kw_only=True, frozen=True)
class Equipment:
    """What the robot is built of in a period."""

    wrist_camera_off: float = 0.0
    """How far the wrist camera is out of place, in metres."""

    hard_grip_force: float = 24.0
    """How hard each finger holds a cup when squeezing harder, in newtons."""

    hard_pull: float = 100.0
    """How hard the robot pulls when pulling harder, in newtons."""

    built_hand_offset: float = 0.0
    """How far the reference post itself is out of place, which every reading of
    the fingers shows, in metres."""


@dataclass(kw_only=True, frozen=True)
class Period:
    """A stretch of time in which the workshop stays the same."""

    first_number: int
    """The number of its first failure."""

    causes: dict[Task, tuple[Source, ...]]
    """What can be wrong with each task."""

    equipment: Equipment
    """What the robot is built of."""

    strengths: dict[Task, dict[Colour, Strength]]
    """How strong the objects of each colour are; only these colours occur."""

    shiny: Colour
    """The colour of the cups that both cameras see beside their true place when
    the source is a reflection."""


# %% one drawn case


@dataclass(kw_only=True, frozen=True)
class WorkshopCase:
    """A case with the circumstances that hold for it."""

    case: Case
    """What is wrong, and how much force the object bears."""

    number: int
    """How many failures came before."""

    colour: Colour
    """The colour of the object."""

    period: Period
    """The period it falls into."""

    wrist_camera_direction: float
    """The direction in which the wrist camera is out of place, in radians."""


# %% the workshop


@dataclass(kw_only=True)
class Workshop:
    """Draws failures one after another.

    The seed decides which colour is strong or weak and which one changes, so
    that workshops with other seeds have other facts to learn.
    """

    seed: int
    """The seed of everything."""

    share_of_two_causes: float = 0.25
    """How often two things are wrong at once."""

    share_of_cups: float = 0.6
    """How often the task is a cup."""

    slippery_cup_limit: float = 0.4
    """How slippery a cup is at most, from 0 for slightly to 1 for very slippery;
    beyond this limit the robot drops most cups even when it squeezes them."""

    periods: list[Period] = field(init=False)
    """The periods in order."""

    def __post_init__(self) -> None:
        generator = np.random.default_rng([self.seed, 0])
        first = self.draw_first_period(generator=generator)
        second = replace(
            first,
            first_number=100,
            causes=self.known_causes(is_camera_repaired=True),
            equipment=Equipment(
                wrist_camera_off=0.022, hard_grip_force=40.0, hard_pull=150.0
            ),
            strengths={
                task: strengths
                | self.draw_new_colours(task=task, generator=generator, known=strengths)
                for task, strengths in first.strengths.items()
            },
        )
        third = replace(
            second,
            first_number=200,
            causes={
                Task.CUP: self.known_causes(is_camera_repaired=False)[Task.CUP]
                + (Source.MIRRORED, Source.OVERFULL),
                Task.DRAWER: self.known_causes(is_camera_repaired=False)[Task.DRAWER]
                + (Source.STOOL_IN_THE_WAY, Source.CLOSES_ITSELF),
            },
            equipment=replace(second.equipment, wrist_camera_off=0.0),
            strengths={
                task: self.swap_two(strengths=strengths, generator=generator)
                for task, strengths in second.strengths.items()
            },
        )
        self.periods = [first, second, third]

    # %% the periods

    def draw_first_period(self, *, generator: np.random.Generator) -> Period:
        """
        :param generator: The source of chance.
        :return: The period in which the robot starts.
        """
        strengths = {
            task: dict(
                zip(
                    generator.permutation(list(Colour))[:5],
                    [
                        Strength.WEAK,
                        Strength.WEAK,
                        Strength.MIDDLING,
                        Strength.MIDDLING,
                        Strength.STRONG,
                    ],
                )
            )
            for task in Task
        }
        return Period(
            first_number=0,
            causes={
                Task.CUP: (
                    Source.CAMERA_OFF,
                    Source.HAND_OFF,
                    Source.SLIPPERY,
                    Source.BUMPED,
                ),
                Task.DRAWER: (
                    Source.CAMERA_OFF,
                    Source.HAND_OFF,
                    Source.LATCHED,
                    Source.STUCK,
                ),
            },
            equipment=Equipment(),
            strengths=strengths,
            shiny=generator.choice(list(strengths[Task.CUP])),
        )

    @staticmethod
    def known_causes(*, is_camera_repaired: bool) -> dict[Task, tuple[Source, ...]]:
        """
        :param is_camera_repaired: Whether the fixed camera cannot be out of place.
        :return: What can be wrong from the second period on.
        """
        camera = () if is_camera_repaired else (Source.CAMERA_OFF,)
        return {
            Task.CUP: (
                *camera,
                Source.HAND_OFF,
                Source.SLIPPERY,
                Source.WOBBLY,
                Source.PLACE_NOT_FLAT,
            ),
            Task.DRAWER: (
                *camera,
                Source.HAND_OFF,
                Source.SLIPPERY,
                Source.LATCHED,
                Source.STUCK,
                Source.LOCKED,
            ),
        }

    @staticmethod
    def draw_new_colours(
        *,
        task: Task,
        generator: np.random.Generator,
        known: dict[Colour, Strength],
    ) -> dict[Colour, Strength]:
        """
        :param task: The task.
        :param generator: The source of chance.
        :param known: The colours that occur already.
        :return: The other colours, each with a strength.
        """
        colours = [colour for colour in Colour if colour not in known]
        strengths = generator.permutation(list(Strength))
        return dict(zip(colours, strengths))

    @staticmethod
    def swap_two(
        *, strengths: dict[Colour, Strength], generator: np.random.Generator
    ) -> dict[Colour, Strength]:
        """
        :param strengths: The strength of each colour.
        :param generator: The source of chance.
        :return: The same, with a weak and a strong colour exchanged.
        """
        weak, strong = (
            generator.choice(
                [colour for colour, found in strengths.items() if found is wanted]
            )
            for wanted in (Strength.WEAK, Strength.STRONG)
        )
        return strengths | {weak: Strength.STRONG, strong: Strength.WEAK}

    def find_period(self, *, number: int) -> Period:
        """
        :param number: The number of a failure.
        :return: The period it falls into.
        """
        return [period for period in self.periods if period.first_number <= number][-1]

    # %% drawing

    def draw(self, *, number: int, is_exam: bool, attempt: int) -> WorkshopCase:
        """
        Draw a case, which may still turn out not to fail.

        :param number: How many failures came before.
        :param is_exam: Whether it belongs to the exam and not to the stream.
        :param attempt: How many draws for the same place came before.
        :return: The case.
        """
        generator = np.random.default_rng([self.seed, 1, number, is_exam, attempt])
        period = self.find_period(number=number)
        task = Task.CUP if generator.uniform() < self.share_of_cups else Task.DRAWER
        size = 2 if generator.uniform() < self.share_of_two_causes else 1
        causes = [
            Source(cause)
            for cause in generator.choice(period.causes[task], size=size, replace=False)
        ]
        colour = generator.choice(list(period.strengths[task]))
        if Source.MIRRORED in causes:
            colour = period.shiny
        cup_range, handle_range = period.strengths[task][colour].value
        weakest, strongest = cup_range if task is Task.CUP else handle_range
        shine = np.random.default_rng([self.seed, 2]).uniform(0, 2 * np.pi)
        return WorkshopCase(
            case=Case(
                identifier=f"{'exam' if is_exam else 'case'}_{number:03d}",
                task=task,
                seed=int(generator.integers(2**31 - 1)),
                problems=tuple(
                    Problem(
                        source=cause,
                        strength=float(
                            generator.uniform(
                                0.0,
                                self.slippery_cup_limit
                                if task is Task.CUP and cause is Source.SLIPPERY
                                else 1.0,
                            )
                        ),
                        direction=float(generator.uniform(0, 2 * np.pi)),
                    )
                    for cause in causes
                ),
                damage_limit=float(generator.uniform(weakest, strongest)),
            ),
            number=number,
            colour=colour,
            period=period,
            wrist_camera_direction=float(shine),
        )
