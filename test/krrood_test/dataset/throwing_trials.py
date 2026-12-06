"""
Trials of throwing a ball into a basket, where only a steep enough angle lands the ball,
to try parameter spaces, campaigns and analyses on without a simulation.
"""

from __future__ import annotations

from abc import ABC
from contextlib import contextmanager
from dataclasses import dataclass, field
from functools import cached_property

import numpy as np
from sqlalchemy.orm import Session
from typing_extensions import Iterator

from krrood.bounds import Bounds
from krrood.entity_query_language.factories import ConditionType, variable
from krrood.entity_query_language.query.match import Match
from krrood.ormatic.data_access_objects.dao import DataAccessObject
from krrood.ormatic.utils import create_engine
from krrood.patterns.classproperty import classproperty
from krrood.parametrization.trials.campaigns import TrialPerformer, TrialSetup
from krrood.parametrization.trials.database import DatabaseTrialStore
from krrood.parametrization.trials.models import TrialModel
from krrood.parametrization.trials.parameter_spaces import ParameterSpace
from krrood.parametrization.trials.starting_states import (
    StartingStateRecipe,
    StateReacher,
    StateStore,
)
from krrood.parametrization.trials.records import (
    InformedField,
    Trial,
    TrialMeasurements,
    TrialParameters,
)
from krrood.parametrization.trials.steps import (
    ParametersWithSteps,
    TrialStep,
    TrialWithSteps,
)
from krrood.parametrization.trials.structure_campaigns import StructureSpace

# %% the parameters of a throw


@dataclass(kw_only=True)
class ReleasePoint:
    """
    Where the hand lets go of the ball.
    """

    height: float
    """
    How high above the floor, in metres.
    """


@dataclass(kw_only=True)
class ThrowBall:
    """
    The action of throwing a ball, whose defaults the throwing trials inform.
    """

    aim_angle: float = 0.3
    """
    The angle above the horizon to aim at, in radians.
    """

    release_height: float = 1.0
    """
    How high above the floor to let go of the ball, in metres.
    """


@dataclass(kw_only=True)
class ThrowParameters(TrialParameters):
    """
    Everything a throw varies by.
    """

    angle: float
    """
    The angle above the horizon the ball leaves the hand at, in radians.
    """

    speed: float
    """
    How fast the ball leaves the hand, in m/s.
    """

    release: ReleasePoint
    """
    Where the hand lets go.
    """


@dataclass(kw_only=True)
class Court:
    """
    Where throws are made from, as the state every throw starts from.
    """

    basket_distance: float
    """
    How far the basket stands from the thrower, in metres.
    """


@dataclass(kw_only=True)
class CourtBuilder(StateReacher[Court]):
    """
    Sets the basket up at a distance that varies around the one aimed for.
    """

    aimed_distance: float
    """
    The distance the basket is meant to stand at, in metres.
    """

    placement_spread: float
    """
    The standard deviation of the distance the basket ends up at, in metres.
    """

    def reach(self) -> Court:
        return Court(
            basket_distance=float(
                np.random.normal(loc=self.aimed_distance, scale=self.placement_spread)
            )
        )


@dataclass(kw_only=True)
class CourtsInADatabase(StateStore[Court]):
    """
    Keeps courts in a database of the ORM interface of the krrood tests.
    """

    database_url: str
    """
    Where the database is, as SQLAlchemy names it.
    """

    @cached_property
    def session(self) -> Session:
        """
        The session the courts are kept and read in.
        """
        return Session(create_engine(self.database_url))

    def prepare(self) -> None:
        """
        Unlike :meth:`StateStore.prepare`, creates the tables of the courts.
        """
        from .ormatic_interface import Base

        Base.metadata.create_all(create_engine(self.database_url))

    def add(self, *, state: Court) -> int:
        from .ormatic_interface import CourtDAO

        court = CourtDAO.to_dao(source_object=state)
        self.session.add(court)
        self.session.commit()
        return court.database_id

    def stored_court(self, *, database_id: int) -> Court:
        """
        :param database_id: The id a court is kept under.
        :return: The court, read back from the database.
        """
        from .ormatic_interface import CourtDAO

        return self.session.get(CourtDAO, database_id).from_dao()


@dataclass(kw_only=True)
class CourtRecipe(StartingStateRecipe[Court]):
    """
    A court whose basket stands within given distances from the thrower.
    """

    database_url: str
    """
    Where the courts are kept.
    """

    wanted_distance: Bounds[float] = field(
        default_factory=lambda: Bounds(lower=1.9, upper=2.1)
    )
    """
    The distances of a court wanted for the throws, in metres.
    """

    placement_spread: float = 0.2
    """
    The standard deviation of the distance the basket ends up at, in metres.
    """

    def create_store(self) -> CourtsInADatabase:
        return CourtsInADatabase(database_url=self.database_url)

    @contextmanager
    def reaching(self) -> Iterator[CourtBuilder]:
        yield CourtBuilder(
            aimed_distance=(self.wanted_distance.lower + self.wanted_distance.upper)
            / 2,
            placement_spread=self.placement_spread,
        )

    def is_wanted(self, *, state: Court) -> bool:
        return (
            self.wanted_distance.lower
            <= state.basket_distance
            < self.wanted_distance.upper
        )


# %% the values a throw may take


@dataclass(kw_only=True)
class ThrowSpace(ParameterSpace[ThrowParameters]):
    """
    The throws a person can make.
    """

    angle: Bounds[float] = field(default_factory=lambda: Bounds(lower=0.0, upper=1.5))
    """
    The values of :attr:`ThrowParameters.angle`.
    """

    speed: Bounds[float] = field(default_factory=lambda: Bounds(lower=1.0, upper=5.0))
    """
    The values of :attr:`ThrowParameters.speed`.
    """

    height: Bounds[float] = field(default_factory=lambda: Bounds(lower=1.0, upper=2.0))
    """
    The values of :attr:`ReleasePoint.height`.
    """

    @classproperty
    def informed_fields(cls) -> list[InformedField]:
        """
        Unlike :attr:`ParameterSpace.informed_fields`, the aimed angle and the release
        height inform the defaults of :class:`ThrowBall`.
        """
        parameters = variable(ThrowParameters, domain=[])
        action = variable(ThrowBall, domain=[])
        return [
            InformedField(parameter=parameters.angle, informed=action.aim_angle),
            InformedField(
                parameter=parameters.release.height, informed=action.release_height
            ),
        ]

    def conditions(self, *, parameters: Match[ThrowParameters]) -> list[ConditionType]:
        return [
            *self.conditions_within(value=parameters.angle, bounds=self.angle),
            *self.conditions_within(value=parameters.speed, bounds=self.speed),
            *self.conditions_within(
                value=parameters.release.height, bounds=self.height
            ),
        ]


@dataclass(kw_only=True)
class FastThrowSpace(ThrowSpace):
    """
    The throws a person can make, of which only the fast half is tried.
    """

    def accepts(self, *, parameters: ThrowParameters) -> bool:
        """
        Unlike :meth:`ParameterSpace.accepts`, only throws of at least 3 m/s are tried.
        """
        return parameters.speed >= 3.0


# %% throwing


@dataclass(kw_only=True)
class ThrowMeasurements(TrialMeasurements):
    """
    What is measured while the ball is thrown.
    """

    reached_angle: float
    """
    The angle the ball actually left the hand at, in radians.
    """


@dataclass(kw_only=True)
class Throw(Trial[ThrowParameters, ThrowMeasurements]):
    """
    One throw, with whether the ball landed in the basket.
    """


@dataclass(kw_only=True)
class SteepThrowsLand(TrialPerformer[ThrowParameters, Throw]):
    """
    Throws that land the ball exactly when the angle the ball leaves the hand at is
    steep enough; wind turns that angle away from the one the hand aims at.
    """

    steepness: Bounds[float] = field(
        default_factory=lambda: Bounds(lower=0.6, upper=0.9)
    )
    """
    The angles that land the ball.
    """

    wind: float = 0.0
    """
    The standard deviation of the angle the wind turns the ball by, in radians.
    """

    def perform(self, *, parameters: ThrowParameters) -> Throw:
        reached_angle = float(parameters.angle + np.random.normal(scale=self.wind))
        return Throw(
            parameters=parameters,
            measurements=ThrowMeasurements(reached_angle=reached_angle),
            succeeded=self.steepness.lower <= reached_angle < self.steepness.upper,
        )


@dataclass(kw_only=True)
class ModelOfThrows(TrialModel[Throw]):
    """
    What throws tell about which of them land.
    """


@dataclass(kw_only=True)
class ThrowsInADatabase(DatabaseTrialStore[Throw]):
    """
    Keeps throws in a database of the ORM interface of the krrood tests.
    """

    @property
    def data_access_object_class(self) -> type[DataAccessObject]:
        from .ormatic_interface import ThrowDAO

        return ThrowDAO


@dataclass(kw_only=True)
class ThrowingSetup(TrialSetup[ThrowParameters, Throw]):
    """
    Steep throws landing, kept in a database.
    """

    database_url: str
    """
    Where the throws are kept.
    """

    starting_state_id: int | None = None
    """
    The database id of the court the throws are made on.
    """

    performer: SteepThrowsLand = field(default_factory=SteepThrowsLand)
    """
    Throws the ball.
    """

    @contextmanager
    def performing(self) -> Iterator[SteepThrowsLand]:
        yield self.performer

    def create_store(self) -> ThrowsInADatabase:
        return ThrowsInADatabase(
            database_url=self.database_url, starting_state_id=self.starting_state_id
        )


# %% throws made of steps


@dataclass(kw_only=True)
class ThrowStep(TrialStep, ABC):
    """
    One step of a throw, of which only its concrete kinds are ever taken.
    """

    duration: float
    """
    How long the step took, in seconds.
    """


@dataclass(kw_only=True)
class WindUp(ThrowStep):
    """
    Swinging the arm back before the ball is let go of.
    """

    backswing: float
    """
    How far the arm is swung back, in radians.
    """


@dataclass(kw_only=True)
class Release(ThrowStep):
    """
    Letting go of the ball.
    """


@dataclass(kw_only=True)
class ThrowWithSteps(TrialWithSteps[ThrowParameters, ThrowMeasurements, ThrowStep]):
    """
    One throw, with the steps the arm went through.
    """


@dataclass(kw_only=True)
class ThrowParametersWithSteps(ParametersWithSteps[ThrowParameters, ThrowStep]):
    """
    What a throw made of steps is tried with.
    """


@dataclass(kw_only=True)
class WoundUpSteepThrowsLand(TrialPerformer[ThrowParametersWithSteps, ThrowWithSteps]):
    """
    Throws that land the ball exactly when the angle the ball leaves the hand at is
    steep enough and the ball is let go of once, right after a far enough wind up.
    """

    steep_throws: SteepThrowsLand = field(default_factory=SteepThrowsLand)
    """
    Decides whether the angle the ball leaves the hand at lands it.
    """

    minimum_backswing: float = 0.5
    """
    How far the arm is swung back at least for the ball to land, in radians.
    """

    def winds_up_before_release(self, *, steps: list[ThrowStep]) -> bool:
        """
        :param steps: The steps of a throw, in order.
        :return: Whether the ball is let go of once, as the last step, right after a
            wind up of at least :attr:`minimum_backswing`.
        """
        return (
            len(steps) >= 2
            and [type(step) for step in steps].count(Release) == 1
            and isinstance(steps[-1], Release)
            and isinstance(steps[-2], WindUp)
            and steps[-2].backswing >= self.minimum_backswing
        )

    def perform(self, *, parameters: ThrowParametersWithSteps) -> ThrowWithSteps:
        throw = self.steep_throws.perform(parameters=parameters.trial_parameters)
        return ThrowWithSteps(
            parameters=parameters.trial_parameters,
            measurements=throw.measurements,
            succeeded=throw.succeeded
            and self.winds_up_before_release(steps=parameters.steps),
            steps=parameters.steps,
        )


@dataclass(kw_only=True)
class ModelOfThrowsWithSteps(TrialModel[ThrowWithSteps]):
    """
    What throws, with the steps of each, tell about which of them land.
    """


@dataclass(kw_only=True)
class ThrowsWithStepsInADatabase(DatabaseTrialStore[ThrowWithSteps]):
    """
    Keeps throws with their steps in a database of the ORM interface of the krrood tests.
    """

    @property
    def data_access_object_class(self) -> type[DataAccessObject]:
        from .ormatic_interface import ThrowWithStepsDAO

        return ThrowWithStepsDAO


# %% trying the structure of throws


@dataclass(kw_only=True)
class ThrowStructureSpace(StructureSpace[ThrowParametersWithSteps]):
    """
    The throws a person can make, with up to three steps of winding up and letting go.
    """

    parameter_space: ThrowSpace = field(default_factory=ThrowSpace)

    duration: Bounds[float] = field(
        default_factory=lambda: Bounds(lower=0.1, upper=0.5)
    )
    """
    The values of :attr:`ThrowStep.duration`.
    """

    backswing: Bounds[float] = field(
        default_factory=lambda: Bounds(lower=0.0, upper=1.0)
    )
    """
    The values of :attr:`WindUp.backswing`.
    """

    def step_conditions(self, *, step: Match[ThrowStep]) -> list[ConditionType]:
        conditions = ParameterSpace.conditions_within(
            value=step.duration, bounds=self.duration
        )
        if issubclass(step._type_, WindUp):
            conditions += ParameterSpace.conditions_within(
                value=step.backswing, bounds=self.backswing
            )
        return conditions


@dataclass(kw_only=True)
class ThrowingWithStepsSetup(TrialSetup[ThrowParametersWithSteps, ThrowWithSteps]):
    """
    Throws made of steps landing, kept in a database.
    """

    database_url: str
    """
    Where the throws are kept.
    """

    starting_state_id: int | None = None
    """
    The database id of the court the throws are made on.
    """

    performer: WoundUpSteepThrowsLand = field(default_factory=WoundUpSteepThrowsLand)
    """
    Throws the ball, step by step.
    """

    @contextmanager
    def performing(self) -> Iterator[WoundUpSteepThrowsLand]:
        yield self.performer

    def create_store(self) -> ThrowsWithStepsInADatabase:
        return ThrowsWithStepsInADatabase(
            database_url=self.database_url, starting_state_id=self.starting_state_id
        )


# %% catching, of steps without parameters


@dataclass(kw_only=True)
class CatchStep(TrialStep, ABC):
    """
    One step of catching a ball, of which no kind has parameters.
    """


@dataclass(kw_only=True)
class Clap(CatchStep):
    """
    Clapping the hands together around the ball.
    """


@dataclass(kw_only=True)
class Grab(CatchStep):
    """
    Closing one hand around the ball.
    """


@dataclass(kw_only=True)
class CatchParametersWithSteps(ParametersWithSteps[ThrowParameters, CatchStep]):
    """
    What catching a throw, made of steps, is tried with.
    """


@dataclass(kw_only=True)
class CatchStructureSpace(StructureSpace[CatchParametersWithSteps]):
    """
    The catches of the throws a person can make, of exactly two steps.
    """

    parameter_space: ThrowSpace = field(default_factory=ThrowSpace)
    """
    The throws that are caught.
    """

    minimum_number_of_steps: int = 2
    """
    Every catch takes two steps.
    """

    maximum_number_of_steps: int = 2
    """
    Every catch takes two steps.
    """

    def step_conditions(self, *, step: Match[CatchStep]) -> list[ConditionType]:
        return []


@dataclass(kw_only=True)
class Catch(TrialWithSteps[ThrowParameters, ThrowMeasurements, CatchStep]):
    """
    One catch of a throw, with the steps the hands went through.
    """


@dataclass(kw_only=True)
class ClapThenGrabHolds(TrialPerformer[CatchParametersWithSteps, Catch]):
    """
    Catches that hold the ball exactly when the hands clap around it and then grab it.
    """

    def perform(self, *, parameters: CatchParametersWithSteps) -> Catch:
        return Catch(
            parameters=parameters.trial_parameters,
            measurements=ThrowMeasurements(
                reached_angle=parameters.trial_parameters.angle
            ),
            succeeded=[type(step) for step in parameters.steps] == [Clap, Grab],
            steps=parameters.steps,
        )


@dataclass(kw_only=True)
class ModelOfCatches(TrialModel[Catch]):
    """
    What catches, with the steps of each, tell about which of them hold the ball.
    """
