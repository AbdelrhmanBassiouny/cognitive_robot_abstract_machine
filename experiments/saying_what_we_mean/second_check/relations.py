"""
What a written goal can say about a kitchen: the same relations for Python and for EQL.

Called with things, a relation gives its value. Called with an EQL expression, it gives
an EQL expression that knows how to say itself in words.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from krrood.entity_query_language.operators.arithmetic import ArithmeticOperation
from krrood.entity_query_language.predicate import (
    Predicate,
    RenderedFields,
    SymbolicFunction,
    VerbalizationField,
    symbolic_callable_to_function,
)
from krrood.entity_query_language.verbalization.fragments.base import (
    PhraseFragment,
    VerbalizationFragment,
    WordFragment,
)
from krrood.entity_query_language.verbalization.grammar.framework.phrase_rule import (
    PhraseRule,
    RuleContext,
)
from krrood.entity_query_language.verbalization.vocabulary.english import Prepositions
from krrood.entity_query_language.verbalization.vocabulary.parts_of_speech import (
    Adjective,
    Copula,
    Noun,
    Verb,
    clause,
)

from situation import Place, Thing

# %% words


def noun_of(field: VerbalizationField) -> Noun:
    """
    :param field: What a relation is about.
    :return: *the plate* for a known thing, *a Thing* for one that is quantified over.
    """
    if isinstance(field.value, Thing | Place):
        return Noun.the(head=field.value.name)
    if isinstance(field.value, str):
        return Noun.the(head=field.value)
    return Noun(content=field)


def name_of(other: Thing | Place | str) -> str:
    """
    :param other: A thing, a place or the name of one.
    :return: Its name.
    """
    return other if isinstance(other, str) else other.name


class Calculation(PhraseRule):
    """
    Reads a calculation back as *0.7 times the radius*; EQL itself has no words for one.
    """

    construct = ArithmeticOperation

    def build(
        self, *, node: ArithmeticOperation, context: RuleContext
    ) -> VerbalizationFragment:
        word = {"*": "times", "+": "plus", "-": "minus", "/": "divided by"}
        symbol = node.math_operator.symbol
        return PhraseFragment(
            parts=[
                context.child(node=node.left),
                WordFragment(text=word.get(symbol, symbol)),
                context.child(node=node.right),
            ]
        )


# %% relations that hold or do not


@dataclass(kw_only=True, eq=False)
class IsTouching(Predicate):
    """
    Whether a thing touches another thing, a place or the floor.
    """

    thing: Thing
    """
    The thing.
    """

    other: Thing | Place | str
    """
    What it may touch.
    """

    def __call__(self) -> bool:
        return name_of(self.other) in self.thing.touching

    @classmethod
    def _verbalization_fragment_(
        cls, *, fields: RenderedFields
    ) -> VerbalizationFragment:
        return clause(
            noun_of(fields["thing"]), Verb(lemma="touch"), noun_of(fields["other"])
        )


@dataclass(kw_only=True, eq=False)
class IsInside(Predicate):
    """
    Whether all of a thing is in an enclosed place.
    """

    thing: Thing
    """
    The thing.
    """

    place: Place | str
    """
    A whole place, or one of its parts by name, such as *sink, basin*.
    """

    def __call__(self) -> bool:
        name = name_of(self.place)
        return any(
            part == name or part.startswith(f"{name}, ") for part in self.thing.inside
        )

    @classmethod
    def _verbalization_fragment_(
        cls, *, fields: RenderedFields
    ) -> VerbalizationFragment:
        return clause(
            noun_of(fields["thing"]),
            Copula(),
            Adjective(word="completely"),
            Prepositions.IN,
            noun_of(fields["place"]),
        )


# %% relations with a number


@dataclass(kw_only=True, eq=False)
class Gap(SymbolicFunction):
    """
    The free distance between a thing and another thing or place, box to box, in metres.
    """

    thing: Thing
    """
    The thing.
    """

    other: Thing | Place | str
    """
    What it is measured to.
    """

    def __call__(self) -> float:
        return self.thing.gap_to[name_of(self.other)]

    @classmethod
    def _verbalization_fragment_(
        cls, *, fields: RenderedFields
    ) -> VerbalizationFragment:
        return clause(
            Noun.the(head="free distance in metres"),
            Prepositions.FROM,
            noun_of(fields["thing"]),
            Prepositions.TO,
            noun_of(fields["other"]),
        )


@dataclass(kw_only=True, eq=False)
class CentreDistance(SymbolicFunction):
    """
    The horizontal distance between the centres of two things, in metres.
    """

    thing: Thing
    """
    One thing.
    """

    other: Thing | str
    """
    The other thing.
    """

    def __call__(self) -> float:
        return self.thing.centre_distance_to[name_of(self.other)]

    @classmethod
    def _verbalization_fragment_(
        cls, *, fields: RenderedFields
    ) -> VerbalizationFragment:
        return clause(
            Noun.the(head="horizontal distance in metres"),
            Prepositions.FROM,
            Noun.the(head="centre"),
            Prepositions.OF,
            noun_of(fields["thing"]),
            Prepositions.TO,
            Noun.the(head="centre"),
            Prepositions.OF,
            noun_of(fields["other"]),
        )


@dataclass(kw_only=True, eq=False)
class Opening(SymbolicFunction):
    """
    How far a door or drawer is open, from 0 for shut to 1 for fully open.
    """

    place: Place
    """
    The furniture it belongs to.
    """

    door: str = ""
    """
    The name of the door or drawer, empty for the one that is open widest.
    """

    def __call__(self) -> float:
        if self.door:
            return self.place.openings[self.door]
        return max(self.place.openings.values(), default=0.0)

    @classmethod
    def _verbalization_fragment_(
        cls, *, fields: RenderedFields
    ) -> VerbalizationFragment:
        door = fields["door"].value if "door" in fields else ""
        return clause(
            Noun.the(head="opening from 0 to 1"),
            Prepositions.OF,
            Noun.the(head=door or "widest open door or drawer"),
            Prepositions.OF,
            noun_of(fields["place"]),
        )


class Measure(StrEnum):
    """
    What is measured of a single thing, in the words it is read back with.
    """

    HEIGHT = "height in metres above the floor"
    TILT = "tilt in degrees from the way it stood at the start"
    MOVED = "distance in metres from where it was at the start"
    RADIUS = "radius in metres"


@dataclass(kw_only=True, eq=False)
class SingleThingMeasure(SymbolicFunction):
    """
    A number that belongs to one thing.
    """

    thing: Thing
    """
    The thing.
    """

    measure: Measure
    """
    Which number.
    """

    def __call__(self) -> float:
        match self.measure:
            case Measure.HEIGHT:
                return self.thing.height_above_floor
            case Measure.TILT:
                return self.thing.tilt
            case Measure.MOVED:
                return self.thing.moved
            case Measure.RADIUS:
                return self.thing.radius

    @classmethod
    def _verbalization_fragment_(
        cls, *, fields: RenderedFields
    ) -> VerbalizationFragment:
        return clause(
            Noun.the(head=str(fields["measure"].value)),
            Prepositions.OF,
            noun_of(fields["thing"]),
        )


# %% the names a goal uses

is_touching = symbolic_callable_to_function(IsTouching)
"""
Whether a thing touches something.
"""

is_inside = symbolic_callable_to_function(IsInside)
"""
Whether all of a thing is in an enclosed place.
"""

gap = symbolic_callable_to_function(Gap)
"""
The free distance between a thing and something else.
"""

centre_distance = symbolic_callable_to_function(CentreDistance)
"""
The horizontal distance between two centres.
"""

opening = symbolic_callable_to_function(Opening)
"""
How far a door or drawer is open.
"""


def height(*, thing: Thing) -> float:
    """
    :param thing: A thing.
    :return: How high its lowest point is above the floor, in metres.
    """
    return symbolic_callable_to_function(SingleThingMeasure)(
        thing=thing, measure=Measure.HEIGHT
    )


def tilt(*, thing: Thing) -> float:
    """
    :param thing: A thing.
    :return: How far it is tipped from the way it stood at the start, in degrees.
    """
    return symbolic_callable_to_function(SingleThingMeasure)(
        thing=thing, measure=Measure.TILT
    )


def moved(*, thing: Thing) -> float:
    """
    :param thing: A thing.
    :return: How far it is from where it was at the start, in metres.
    """
    return symbolic_callable_to_function(SingleThingMeasure)(
        thing=thing, measure=Measure.MOVED
    )


def radius(*, thing: Thing) -> float:
    """
    :param thing: A thing.
    :return: Half the diagonal of its footprint, in metres.
    """
    return symbolic_callable_to_function(SingleThingMeasure)(
        thing=thing, measure=Measure.RADIUS
    )
