"""
Short ways to say statements for the tests.
"""

from __future__ import annotations

from entries import Limit
from failures import Colour, Ending, ObjectKind, Plan
from statements import (
    CodeWord,
    Conditions,
    ExceptionStatement,
    LinkStatement,
    RuleStatement,
    Statement,
    Statements,
    Strength,
    StrengthStatement,
)


def number_statements(*said: Statement) -> Statements:
    """
    :param said: What some entries say.
    :return: All of them, numbered from 1 in this order.
    """
    return Statements(by_number=dict(enumerate(said, 1)))


def link(
    *, station: int, model: int, exceptions: tuple[Strength, ...] = ()
) -> Statement:
    """
    :param station: A station.
    :param model: The station it is built like.
    :param exceptions: What is different there.
    :return: The statement that says so.
    """
    return LinkStatement(station=station, model=model, exceptions=exceptions)


def cups(*, bears: bool) -> Strength:
    """
    :param bears: Whether they bear the harder squeeze.
    :return: The strength of white cups.
    """
    return Strength(kind=ObjectKind.CUP, colour=Colour.WHITE, bears=bears)


def fact(*, station: int, bears: bool) -> Statement:
    """
    :param station: A station.
    :param bears: Whether white cups bear the harder squeeze there.
    :return: The statement that says so.
    """
    return StrengthStatement(station=station, strength=cups(bears=bears))


def limit(*, above: float | None = None, below: float | None = None) -> Limit:
    """
    :param above: The lower bound of how far the cameras are apart.
    :param below: The upper bound, when there is no lower one.
    :return: The limit.
    """
    is_above = above is not None
    return Limit(
        attribute_name="cameras_apart",
        is_above=is_above,
        bound=above if is_above else below,
    )


def name(
    *,
    station: int | None,
    word: CodeWord,
    limits: tuple[Limit, ...] = (),
    words: tuple[CodeWord, ...] = (),
) -> Statement:
    """
    :param station: Where, ``None`` for everywhere.
    :param word: The name that is given.
    :param limits: Within which limits.
    :param words: Which other names have to hold.
    :return: The rule that gives the name.
    """
    return RuleStatement(
        station=station,
        conditions=Conditions(limits=limits, words=words),
        conclusion=word,
    )


def take_back(
    *, station: int | None, word: CodeWord, limits: tuple[Limit, ...]
) -> Statement:
    """
    :param station: Where, ``None`` for everywhere.
    :param word: The name that is taken back.
    :param limits: Within which limits.
    :return: The exception.
    """
    return ExceptionStatement(
        station=station, conditions=Conditions(limits=limits), word=word
    )


def act(
    *,
    station: int | None,
    plan: Plan,
    limits: tuple[Limit, ...] = (),
    words: tuple[CodeWord, ...] = (),
    bears: bool | None = None,
) -> Statement:
    """
    :param station: Where, ``None`` for everywhere.
    :param plan: What to do after a white cup was dropped.
    :param limits: Within which limits.
    :param words: Which names have to hold.
    :param bears: Whether it asks what the cup bears.
    :return: The rule that leads to the plan.
    """
    return RuleStatement(
        station=station,
        conditions=Conditions(
            kind=ObjectKind.CUP,
            ending=Ending.SLID_OUT,
            colours=(Colour.WHITE,),
            limits=limits,
            words=words,
            bears=bears,
        ),
        conclusion=plan,
    )
