"""
Reads what a Python goal demands without rewriting it by hand: its ``and``, ``or`` and
``not`` are found in its syntax tree, and it is run on stand-ins that remember what is
asked of them.

Where the code branches on something unknown, it is run once for each way.
"""

from __future__ import annotations

import ast
import math
from dataclasses import dataclass, field
from types import CodeType
from typing_extensions import Callable, Iterable

from checks import allowed_builtins
from conditions import (
    Amount,
    AmountCompares,
    Comparison,
    Condition,
    Every,
    Fact,
    FactHolds,
    Known,
    Opposite,
    Relation,
    Some,
    radius_of,
)
from krrood.exceptions import DataclassException
from krrood.patterns.called_positionally import called_positionally
from relations import name_of
from situation import Situation

# %% why a goal cannot be read


@dataclass(kw_only=True)
class CannotBeRead(DataclassException):
    """
    A goal does something that the common form has no words for.
    """

    reason: str
    """
    What it does.
    """

    def error_message(self) -> str:
        return f"This goal cannot be read: {self.reason}."

    def suggest_correction(self) -> str:
        return "Leave this goal out and count it as not readable."


# %% running every way


@dataclass(kw_only=True)
class Ways:
    """
    The ways a goal can run, taken one after the other.
    """

    limit: int = 5000
    """
    How many ways are followed before the goal counts as not readable.
    """

    answers: list[bool] = field(default_factory=list)
    """
    What each open question is answered with in the current way, in order.
    """

    asked: list[Condition] = field(default_factory=list)
    """
    The questions the current way has met so far.
    """

    def decide(self, *, condition: Condition) -> bool:
        """
        :param condition: Something the code branches on.
        :return: Its answer in this way, the same each time it is asked.
        """
        if condition in self.asked:
            return self.answers[self.asked.index(condition)]
        self.asked.append(condition)
        if len(self.asked) > len(self.answers):
            self.answers.append(True)
        return self.answers[len(self.asked) - 1]

    def follow_all(self, *, run: Callable[[], object]) -> Condition:
        """
        :param run: Runs the goal once on stand-ins.
        :return: When the goal holds.
        """
        holding: list[Condition] = []
        for _ in range(self.limit):
            self.asked = []
            result = condition_of(value=run())
            path = tuple(
                question if answer else Opposite(condition=question)
                for question, answer in zip(self.asked, self.answers, strict=True)
            )
            if result != Known(truth=False):
                holding.append(Every(parts=(*path, result)) if path else result)
            while self.answers and not self.answers[-1]:
                self.answers.pop()
            if not self.answers:
                return holding[0] if len(holding) == 1 else Some(parts=tuple(holding))
            self.answers[-1] = False
        raise CannotBeRead(reason=f"it can run in more than {self.limit} ways")


# %% stand-ins


@dataclass(kw_only=True, eq=False)
class UnknownTruth:
    """
    Stands for something that holds or not, which the code may combine and branch on.
    """

    condition: Condition
    """
    What it stands for.
    """

    ways: Ways
    """
    Answers it where the code needs a definite answer.
    """

    def __bool__(self) -> bool:
        return self.ways.decide(condition=self.condition)

    def __int__(self) -> int:
        return int(bool(self))

    __index__ = __int__

    def __add__(self, other: object) -> object:
        return int(self) + other

    def __radd__(self, other: object) -> object:
        return other + int(self)

    def __eq__(self, other: object) -> bool:
        return bool(self) == other

    def __hash__(self) -> int:
        return hash(bool(self))


@dataclass(kw_only=True, eq=False)
class UnknownAmount:
    """
    Stands for a number that the code may calculate and compare with.
    """

    amount: Amount
    """
    What it stands for.
    """

    ways: Ways
    """
    Answers comparisons where the code needs a definite answer.
    """

    def _amount_of_(self, *, value: object) -> Amount:
        """
        :param value: A number or a stand-in for one.
        :return: It as an amount.
        """
        if isinstance(value, UnknownAmount):
            return value.amount
        return Amount(constant=float(value))

    def _changed_(self, *, amount: Amount) -> UnknownAmount:
        """
        :param amount: The result of a calculation.
        :return: Its stand-in.
        """
        return UnknownAmount(amount=amount, ways=self.ways)

    def _compared_(self, *, other: object, comparison: Comparison) -> UnknownTruth:
        """
        :param other: What it is compared with.
        :param comparison: How.
        :return: The stand-in for the outcome.
        """
        difference = self.amount.plus(
            other=self._amount_of_(value=other).scaled(factor=-1.0)
        )
        return UnknownTruth(
            condition=AmountCompares(amount=difference, comparison=comparison),
            ways=self.ways,
        )

    def __add__(self, other: object) -> UnknownAmount:
        return self._changed_(
            amount=self.amount.plus(other=self._amount_of_(value=other))
        )

    __radd__ = __add__

    def __neg__(self) -> UnknownAmount:
        return self._changed_(amount=self.amount.scaled(factor=-1.0))

    def __sub__(self, other: object) -> UnknownAmount:
        return self + -self._changed_(amount=self._amount_of_(value=other))

    def __rsub__(self, other: object) -> UnknownAmount:
        return -self + other

    def __mul__(self, other: object) -> UnknownAmount:
        factor = self._amount_of_(value=other)
        if not factor.shares:
            return self._changed_(amount=self.amount.scaled(factor=factor.constant))
        if not self.amount.shares:
            return self._changed_(amount=factor.scaled(factor=self.amount.constant))
        raise CannotBeRead(reason="it multiplies two measured numbers")

    __rmul__ = __mul__

    def __truediv__(self, other: object) -> UnknownAmount:
        divisor = self._amount_of_(value=other)
        if divisor.shares:
            raise CannotBeRead(reason="it divides by a measured number")
        return self._changed_(amount=self.amount.scaled(factor=1 / divisor.constant))

    def __abs__(self) -> UnknownAmount:
        return self if self >= 0 else -self

    def __float__(self) -> float:
        if self.amount.shares:
            raise CannotBeRead(reason="it needs the exact value of a measured number")
        return self.amount.constant

    def __lt__(self, other: object) -> UnknownTruth:
        return self._compared_(other=other, comparison=Comparison.BELOW)

    def __le__(self, other: object) -> UnknownTruth:
        return self._compared_(other=other, comparison=Comparison.AT_MOST)

    def __gt__(self, other: object) -> UnknownTruth:
        return self._compared_(other=other, comparison=Comparison.ABOVE)

    def __ge__(self, other: object) -> UnknownTruth:
        return self._compared_(other=other, comparison=Comparison.AT_LEAST)

    def __eq__(self, other: object) -> UnknownTruth:
        return self._compared_(other=other, comparison=Comparison.EQUAL)

    __hash__ = None


def condition_of(*, value: object) -> Condition:
    """
    :param value: Something the code uses as a truth value.
    :return: When it is true.
    """
    if isinstance(value, UnknownTruth):
        return value.condition
    if isinstance(value, UnknownAmount):
        raise CannotBeRead(reason="it uses a measured number as a truth value")
    return Known(truth=bool(value))


# %% and, or, not, all and any


@dataclass(kw_only=True)
class Connectives:
    """
    What the code's ``and``, ``or``, ``not``, ``all`` and ``any`` do with stand-ins.
    """

    ways: Ways
    """
    Handed to new stand-ins.
    """

    @called_positionally
    def every(self, *parts: Callable[[], object]) -> object:
        """
        :param parts: The operands of an ``and``, each to be worked out when needed.
        :return: What the ``and`` gives.
        """
        return self._combine_(values=(part() for part in parts), stops_at=False)

    @called_positionally
    def some(self, *parts: Callable[[], object]) -> object:
        """
        :param parts: The operands of an ``or``, each to be worked out when needed.
        :return: What the ``or`` gives.
        """
        return self._combine_(values=(part() for part in parts), stops_at=True)

    @called_positionally
    def every_of(self, values: Iterable[object]) -> object:
        """
        :param values: What ``all`` was given.
        :return: What it gives.
        """
        return self._combine_(values=values, stops_at=False, empty=True)

    @called_positionally
    def some_of(self, values: Iterable[object]) -> object:
        """
        :param values: What ``any`` was given.
        :return: What it gives.
        """
        return self._combine_(values=values, stops_at=True, empty=False)

    @called_positionally
    def opposite(self, value: object) -> object:
        """
        :param value: The operand of a ``not``.
        :return: What the ``not`` gives.
        """
        if not isinstance(value, UnknownTruth):
            return not value
        return UnknownTruth(
            condition=Opposite(condition=value.condition), ways=self.ways
        )

    def names(self) -> dict[str, Callable[..., object]]:
        """
        :return: These functions under the names rewritten code calls them by.
        """
        return {
            "_every_": self.every,
            "_some_": self.some,
            "_opposite_": self.opposite,
            "all": self.every_of,
            "any": self.some_of,
        }

    def _combine_(
        self, *, values: Iterable[object], stops_at: bool, empty: object = None
    ) -> object:
        """
        :param values: The operands, worked out one after the other.
        :param stops_at: The truth value that settles the outcome.
        :param empty: What is given if there are no operands.
        :return: The outcome, a stand-in if an operand is unknown.
        """
        unknown: list[Condition] = []
        last = empty
        for last in values:
            if isinstance(last, UnknownTruth):
                unknown.append(last.condition)
            elif bool(last) is stops_at:
                if not unknown:
                    return last
                unknown.append(Known(truth=stops_at))
                break
        if not unknown:
            return last
        kind = Some if stops_at else Every
        return UnknownTruth(
            condition=unknown[0] if len(unknown) == 1 else kind(parts=tuple(unknown)),
            ways=self.ways,
        )


class ConnectiveRewriting(ast.NodeTransformer):
    """
    Puts calls to :class:`Connectives` in the place of ``and``, ``or`` and ``not``.
    """

    def _call_(self, *, function: str, arguments: list[ast.expr]) -> ast.Call:
        """
        :param function: The name to call.
        :param arguments: What to call it with.
        :return: The call.
        """
        return ast.Call(
            func=ast.Name(id=function, ctx=ast.Load()), args=arguments, keywords=[]
        )

    def _postponed_(self, *, expression: ast.expr) -> ast.Lambda:
        """
        :param expression: An operand.
        :return: It, to be worked out when called.
        """
        nothing = ast.arguments(
            posonlyargs=[], args=[], kwonlyargs=[], kw_defaults=[], defaults=[]
        )
        return ast.Lambda(args=nothing, body=expression)

    def visit_BoolOp(self, node: ast.BoolOp) -> ast.expr:
        self.generic_visit(node)
        return self._call_(
            function="_every_" if isinstance(node.op, ast.And) else "_some_",
            arguments=[self._postponed_(expression=value) for value in node.values],
        )

    def visit_UnaryOp(self, node: ast.UnaryOp) -> ast.expr:
        self.generic_visit(node)
        if not isinstance(node.op, ast.Not):
            return node
        return self._call_(function="_opposite_", arguments=[node.operand])

    def visit_Compare(self, node: ast.Compare) -> ast.expr:
        self.generic_visit(node)
        if len(node.ops) == 1:
            return node
        sides = [node.left, *node.comparators]
        return self._call_(
            function="_every_",
            arguments=[
                self._postponed_(
                    expression=ast.Compare(left=left, ops=[how], comparators=[right])
                )
                for left, how, right in zip(sides, node.ops, sides[1:])
            ],
        )


# %% the kitchen a stand-in goal sees


@dataclass(kw_only=True, eq=False)
class Named:
    """
    A thing or place of which nothing but its name is known.
    """

    name: str
    """
    Its name.
    """


@dataclass(kw_only=True)
class UnknownKitchen:
    """
    A kitchen in which only the names and the sizes of the things are known.
    """

    start: Situation
    """
    Where the names and sizes are taken from.
    """

    ways: Ways
    """
    Handed to the stand-ins.
    """

    objects: dict[str, Named] = field(default_factory=dict)
    """
    The things and places by their names.
    """

    def __post_init__(self):
        self.objects = {
            entry.name: Named(name=entry.name)
            for entry in (*self.start.things, *self.start.places)
        }

    @property
    def things(self) -> list[Named]:
        """
        :return: Every movable thing.
        """
        return [self.objects[thing.name] for thing in self.start.things]

    @called_positionally
    def thing(self, name: str) -> Named:
        """
        :param name: The name of a thing.
        :return: That thing.
        """
        return self.objects[self.start.thing(name).name]

    @called_positionally
    def place(self, name: str) -> Named:
        """
        :param name: The name of a place.
        :return: That place.
        """
        return self.objects[self.start.place(name).name]

    def ask(self, *, relation: Relation, subject: object, other: object = "") -> object:
        """
        :param relation: What the goal asks.
        :param subject: What about.
        :param other: The second object, or the door.
        :return: A stand-in for the answer.
        """
        fact = Fact(relation=relation, subject=name_of(subject), other=name_of(other))
        if relation.is_true_or_false:
            return UnknownTruth(condition=FactHolds(fact=fact), ways=self.ways)
        return UnknownAmount(amount=Amount(shares=((fact, 1.0),)), ways=self.ways)

    def relations(self) -> dict[str, Callable[..., object]]:
        """
        :return: The relations under the names a goal calls them by.
        """

        def about_a_pair(relation: Relation) -> Callable[..., object]:
            return lambda *, thing, other: self.ask(
                relation=relation, subject=thing, other=other
            )

        def about_one(relation: Relation) -> Callable[..., object]:
            return lambda *, thing: self.ask(relation=relation, subject=thing)

        pairs = (Relation.IS_TOUCHING, Relation.GAP, Relation.CENTRE_DISTANCE)
        singles = (Relation.HEIGHT, Relation.TILT, Relation.MOVED)
        return {
            **{str(relation): about_a_pair(relation) for relation in pairs},
            **{str(relation): about_one(relation) for relation in singles},
            str(Relation.IS_INSIDE): lambda *, thing, place: self.ask(
                relation=Relation.IS_INSIDE, subject=thing, other=place
            ),
            str(Relation.OPENING): lambda *, place, door="": self.ask(
                relation=Relation.OPENING, subject=place, other=door
            ),
            str(Relation.RADIUS): lambda *, thing: UnknownAmount(
                amount=radius_of(thing=thing.name, start=self.start), ways=self.ways
            ),
        }


# %% reading a goal


def compile_for_stand_ins(*, code: str) -> CodeType:
    """
    :param code: Source code of goals.
    :return: It, compiled so that it can be run on stand-ins.
    """
    tree = ConnectiveRewriting().visit(ast.parse(code))
    return compile(ast.fix_missing_locations(tree), "goal", "exec")


def read_python_goal(*, code: str, name: str, start: Situation) -> Condition:
    """
    :param code: The source code of the goal.
    :param name: The name of its function.
    :param start: The kitchen it is about.
    :return: When it holds.
    """
    ways = Ways()
    kitchen = UnknownKitchen(start=start, ways=ways)
    space = {
        "__builtins__": allowed_builtins(),
        "math": math,
        **Connectives(ways=ways).names(),
        **kitchen.relations(),
    }
    exec(compile_for_stand_ins(code=code), space)
    return ways.follow_all(run=lambda: space[name](kitchen))
