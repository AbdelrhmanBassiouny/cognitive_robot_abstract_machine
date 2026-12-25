"""
Puts the goals of the second check to seven uses, as they were written and with their
relations spelled out as fields of a record, and counts what works and what is right.

python goals/seven_uses.py > goals/seven_uses.json
"""

from __future__ import annotations

import json
import math
import random
import signal
import sys
import time
from collections import Counter
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path

HERE = Path(__file__).resolve().parent
WRITTEN = HERE.parent.parent / "saying_what_we_mean"
sys.path[:0] = [
    str(HERE.parent),
    str(WRITTEN / "trust_test"),
    str(WRITTEN / "second_check"),
    str(WRITTEN),
]

import krrood.ontomatic  # noqa: E402, F401  (EQL does not load without it)
from conditions import Condition, Every, Fact, Known  # noqa: E402
from krrood.entity_query_language.core.variable import Literal  # noqa: E402
from krrood.entity_query_language.factories import (  # noqa: E402
    a,
    and_,
    entity,
    get_false_statements,
    probability_of,
    variable,
)
from krrood.entity_query_language.operators.comparator import Comparator  # noqa: E402
from krrood.entity_query_language.operators.core_logical_operators import (  # noqa: E402
    AND,
    flatten_operands,
)
from krrood.entity_query_language.verbalization.pipeline import (  # noqa: E402
    verbalize_expression,
)
from krrood.parametrization.model_registries import DictRegistry  # noqa: E402
from krrood.parametrization.probabilistic_backend import (  # noqa: E402
    ProbabilisticBackend,
)
from krrood.parametrization.random_events_translator import (  # noqa: E402
    WhereExpressionToRandomEventTranslator,
)
from krrood.probabilistic_models.distributions.distributions import (  # noqa: E402
    SymbolicDistribution,
)
from krrood.probabilistic_models.distributions.uniform import (  # noqa: E402
    UniformDistribution,
)
from krrood.probabilistic_models.probabilistic_circuit.rx.probabilistic_circuit import (  # noqa: E402
    ProbabilisticCircuit,
    ProductUnit,
    leaf,
)
from krrood.probabilistic_models.utils import MissingDict  # noqa: E402
from krrood.random_events.interval import closed  # noqa: E402
from krrood.random_events.variable import (  # noqa: E402
    Continuous,
    variable_from_name_and_type,
)
from laws import KitchenLaws  # noqa: E402
from read_eql import EqlReading  # noqa: E402
from situation import Place, Situation, Thing  # noqa: E402
from small_world import SmallWorld  # noqa: E402
from spelled_out import (  # noqa: E402
    RecordOfFacts,
    SpellingOut,
    without_known_parts,
)
from stored_workshop import StoredWorkshop  # noqa: E402
from typing_extensions import Any  # noqa: E402
from written import ExistingGoal, ExistingGoals  # noqa: E402
from written_goals import Language, holds  # noqa: E402

# %% what is counted


class Use(StrEnum):
    """
    What can be done with a goal once it is written.
    """

    RUN = "1 run on objects in memory"
    DATABASE = "2 asked of a database"
    PROBABILITY = "3 asked of a probability model"
    EXPLAINED = "4 explained when false"
    WORDS = "5 put into words"
    COMPARED = "6 checked against another goal"
    CHANGED = "7 changed by a program"


class Form(StrEnum):
    """
    How the goal is given to the use.
    """

    WRITTEN = "as written"
    SPELLED_OUT = "relations spelled out"


class Took(Exception):
    """
    A use took longer than it may.
    """


def _ring(number: int, frame: Any) -> None:
    """
    :param number: The number of the signal.
    :param frame: Where the program was.
    """
    raise Took("too long")


# %% one task


@dataclass(kw_only=True)
class TaskGoals:
    """
    The goals of one task, put to every use.
    """

    task: str
    """
    The name of the task.
    """

    seconds: int = 10
    """
    How long one use of one goal may take.
    """

    samples: int = 4000
    """
    How many records are drawn to estimate a probability without EQL.
    """

    pairs: int = 60
    """
    How many pairs of goals are compared.
    """

    counts: dict[str, Counter] = field(default_factory=dict)
    """
    By form and use, how often each outcome came.
    """

    disagreements: Counter = field(default_factory=Counter)
    """
    How often two uses said different things of the same goal and kitchen.
    """

    examples: dict[str, str] = field(default_factory=dict)
    """
    By outcome, the first goal it came with.
    """

    spent: Counter = field(default_factory=Counter)
    """
    By form and use, how many seconds it took in all.
    """

    def __post_init__(self) -> None:
        self.all_goals = ExistingGoals(folder=WRITTEN / "second_check")
        self.house = self.all_goals.house(task=self.task)
        self.kitchens = [
            self.house.start,
            *(end.situation for end in self.house.end_states),
        ]
        self.dice = random.Random(self.task)
        self.stored_things = StoredWorkshop(
            parts=self.house.start.things, classes=[Thing, Place]
        )

    # %% counting

    def _count_(
        self, *, form: Form, use: Use, goal: ExistingGoal, ask: Callable[[], str]
    ) -> str:
        """
        :param form: How the goal is given.
        :param use: What is done with it.
        :param goal: The goal.
        :param ask: Does it and says in a few words what came of it.
        :return: What came of it, or why it stopped.
        """
        begun = time.perf_counter()
        signal.signal(signal.SIGALRM, _ring)
        signal.alarm(self.seconds)
        try:
            outcome = ask()
        except Took:
            outcome = f"took more than {self.seconds} seconds"
        except RecursionError:
            outcome = "stops: RecursionError"
        except Exception as reason:
            outcome = f"stops: {type(reason).__name__}"
        signal.alarm(0)
        self.spent[f"{form}, {use}"] += time.perf_counter() - begun
        self.counts.setdefault(f"{form}, {use}", Counter())[outcome] += 1
        self.examples.setdefault(
            f"{form}, {use}: {outcome}",
            f"{goal.task} {goal.written_by} {goal.name}",
        )
        return outcome

    # %% as written

    def _use_as_written_(self, *, goal: ExistingGoal, read: Condition | None) -> None:
        """
        :param goal: A goal.
        :param read: The same goal in the common form, ``None`` where our reader stops.
        """

        def run() -> str:
            said = [goal.holds_in(situation=kitchen) for kitchen in self.kitchens]
            if read is None:
                return "runs, nothing to compare it with"
            return _rightness(
                right=said
                == [read.holds_in(situation=kitchen) for kitchen in self.kitchens]
            )

        def ask_database() -> str:
            thing = variable(Thing, self.house.start.things)
            query = a(entity(thing).where(goal.said_of(situation=self.house.start)))
            found = len(self.stored_things.answer(query=query))
            should = goal.holds_in(situation=self.house.start)
            return _rightness(right=found == should * len(self.house.start.things))

        def ask_model() -> str:
            condition = goal.said_of(situation=self.house.start)
            model = ProbabilisticBackend(model_registry=DictRegistry(models={}))
            probability_of(condition).first(backend=model)
            return "gives a number"

        def explain() -> str:
            return self._explain_(goal=goal)

        def say() -> str:
            sentence = verbalize_expression(goal.said_of(situation=self.house.start))
            return "gives a text" if sentence else "gives nothing"

        def compare() -> str:
            WhereExpressionToRandomEventTranslator(
                conditions_root=goal.said_of(situation=self.house.start)
            ).translate()
            return "can be compared"

        def change() -> str:
            return self._change_(goal=goal)

        for use, ask in {
            Use.RUN: run,
            Use.DATABASE: ask_database,
            Use.PROBABILITY: ask_model,
            Use.EXPLAINED: explain,
            Use.WORDS: say,
            Use.COMPARED: compare,
            Use.CHANGED: change,
        }.items():
            self._count_(form=Form.WRITTEN, use=use, goal=goal, ask=ask)

    def _explain_(self, *, goal: ExistingGoal) -> str:
        """
        :param goal: A goal.
        :return: What the engine names as false in the kitchens where the goal fails.
        """
        found = set()
        for kitchen in self.kitchens:
            condition = goal.said_of(situation=kitchen)
            if holds(answer=condition):
                continue
            reading = EqlReading(start=self.house.start)
            false_parts = [
                part
                for part in flatten_operands(condition, AND)
                if not reading.condition_of(expression=part).holds_in(situation=kitchen)
            ]
            named = [
                reading.condition_of(expression=statement).holds_in(situation=kitchen)
                for statement in get_false_statements(condition)
            ]
            if not named:
                found.add("names nothing in some kitchen")
            elif any(named):
                found.add("names something true in some kitchen")
            elif len(false_parts) > 1:
                found.add("names one, does not name every false requirement")
            else:
                found.add("names what is false")
        if not found:
            return "never false in a recorded kitchen"
        return next(
            outcome
            for outcome in (
                "names nothing in some kitchen",
                "names something true in some kitchen",
                "names one, does not name every false requirement",
                "names what is false",
            )
            if outcome in found
        )

    def _change_(self, *, goal: ExistingGoal) -> str:
        """
        :param goal: A goal.
        :return: Whether a goal whose first number was doubled decides as it should, and as
            before once the number is put back.
        """
        for kitchen in self.kitchens:
            condition = goal.said_of(situation=kitchen)
            if isinstance(condition, bool):
                return "is no EQL condition"
            before = holds(answer=condition)
            numbers = [
                node
                for node in (condition, *condition._descendants_)
                if isinstance(node, Comparator)
                and isinstance(node.right, Literal)
                and isinstance(node.right._value_, int | float)
            ]
            if not numbers:
                return "has no number to change"
            node, old = numbers[0], numbers[0].right
            new = Literal(_value_=2 * old._value_, _type_=type(old._value_))
            node._replace_child_(old_child=old, new_child=new)
            should = EqlReading(start=self.house.start).condition_of(
                expression=condition
            )
            if holds(answer=condition) != should.holds_in(situation=kitchen):
                return "wrong"
            node._replace_child_(old_child=new, new_child=old)
            if holds(answer=condition) != before:
                return "wrong after the change was taken back"
        return "right"

    # %% spelled out

    def _use_spelled_out_(
        self,
        *,
        goal: ExistingGoal,
        read: Condition,
        records: RecordOfFacts,
        rows: list[Any],
        stored: StoredWorkshop,
        model: ProbabilisticBackend,
        drawn: list[dict[Fact, Any]],
    ) -> None:
        """
        :param goal: A goal.
        :param read: The same goal in the common form.
        :param records: The class of the records.
        :param rows: The kitchens as records.
        :param stored: The same in a database.
        :param model: How likely each value of a record is.
        :param drawn: Records drawn from the same chances without EQL.
        """
        said: dict[Use, list[bool]] = {}
        should = [read.holds_in(situation=kitchen) for kitchen in self.kitchens]

        def condition(*, record: Any) -> Any:
            return SpellingOut(records=records, record=record).condition_of(goal=read)

        def query() -> Any:
            record = variable(records.record_type, rows)
            return a(entity(record).where(condition(record=record)))

        def run() -> str:
            found = {one.kitchen for one in query().tolist()}
            said[Use.RUN] = [number in found for number in range(len(rows))]
            return _rightness(right=said[Use.RUN] == should)

        def ask_database() -> str:
            found = {one.kitchen for one in stored.answer(query=query())}
            said[Use.DATABASE] = [number in found for number in range(len(rows))]
            return _rightness(right=said[Use.DATABASE] == should)

        def ask_model() -> str:
            record = variable(records.record_type)
            answer = float(
                probability_of(condition(record=record)).first(backend=model)
            )
            share = sum(
                read.holds_with(answer=values.__getitem__) for values in drawn
            ) / len(drawn)
            likely = max(share, answer)
            if likely < 20 / len(drawn):
                return "gives a number too small to check by drawing"
            allowed = 5 * (max(likely * (1 - likely), 0.001) / len(drawn)) ** 0.5
            return _rightness(right=abs(answer - share) <= allowed)

        def explain() -> str:
            row = next((one for one, right in zip(rows, should) if not right), None)
            if row is None:
                return "never false in a recorded kitchen"
            record = variable(records.record_type, [row])
            named = get_false_statements(condition(record=record))
            return "names something" if named else "names nothing"

        def say() -> str:
            text = verbalize_expression(query())
            return "gives a text" if text else "gives nothing"

        def compare() -> str:
            event = WhereExpressionToRandomEventTranslator(
                conditions_root=condition(record=variable(records.record_type))
            ).translate()
            seen = {read.holds_with(answer=values.__getitem__) for values in drawn}
            if event.is_empty() and (True in seen or any(should)):
                return "wrong: called impossible, and an example exists"
            return "called impossible" if event.is_empty() else "called possible"

        for use, ask in {
            Use.RUN: run,
            Use.DATABASE: ask_database,
            Use.PROBABILITY: ask_model,
            Use.EXPLAINED: explain,
            Use.WORDS: say,
            Use.COMPARED: compare,
        }.items():
            self._count_(form=Form.SPELLED_OUT, use=use, goal=goal, ask=ask)
        if len(said) == 2:
            self.disagreements["kitchens decided in memory and by the database"] += len(
                rows
            )
            self.disagreements["kitchens they decide differently"] += sum(
                one != other
                for one, other in zip(said[Use.RUN], said[Use.DATABASE], strict=True)
            )

    def _compare_pairs_(
        self,
        *,
        goals: list[tuple[ExistingGoal, Condition]],
        records: RecordOfFacts,
        drawn: list[dict[Fact, Any]],
    ) -> None:
        """
        :param goals: Goals with their common form.
        :param records: The class of the records.
        :param drawn: Records to try the goals on.
        """
        for _ in range(self.pairs):
            (first, one), (_, other) = self.dice.sample(goals, 2)

            def compare() -> str:
                record = variable(records.record_type)
                both = and_(
                    *(
                        SpellingOut(records=records, record=record).condition_of(
                            goal=read
                        )
                        for read in (one, other)
                    )
                )
                event = WhereExpressionToRandomEventTranslator(
                    conditions_root=both
                ).translate()
                together = Every(parts=(one, other))
                if event.is_empty():
                    return self._check_impossible_(together=together, drawn=drawn)
                facts = {
                    f"{records.name}.{name}": fact
                    for fact, name in records.fields.items()
                }
                example = {
                    facts[place.name]: _one_of(place=place, values=values)
                    for place, values in event.simple_sets[0].items()
                }
                return (
                    "called possible, and its example fulfils both"
                    if together.holds_with(answer=example.__getitem__)
                    else "wrong: called possible, and its example does not fulfil both"
                )

            outcome = self._count_(
                form=Form.SPELLED_OUT, use=Use.COMPARED, goal=first, ask=compare
            )
            self.counts[f"{Form.SPELLED_OUT}, {Use.COMPARED}"][outcome] -= 1
            self.counts.setdefault("pairs of goals", Counter())[outcome] += 1

    def _check_impossible_(
        self, *, together: Condition, drawn: list[dict[Fact, Any]]
    ) -> str:
        """
        :param together: Two goals that EQL says cannot hold together.
        :param drawn: Records to try them on.
        :return: Whether trying out every kitchen that matters says the same.
        """
        if any(together.holds_with(answer=values.__getitem__) for values in drawn):
            return "wrong: called impossible, and an example exists"
        world = SmallWorld(
            conditions=[together],
            laws=KitchenLaws(start=self.house.start),
            kitchen=self.house.start,
        )
        if not world.is_complete or world.size > 20000:
            return "called impossible, too many kitchens to try them all"
        if any(
            together.holds_with(answer=values.__getitem__)
            for values in world.possible_values()
        ):
            return "wrong: called impossible, and an example exists"
        return "called impossible, and no possible kitchen fulfils both"

    # %% all of it

    def look(self) -> dict[str, Any]:
        """
        :return: What came of every use.
        """
        readable: list[tuple[ExistingGoal, Condition]] = []
        for goal in self.all_goals.goals:
            if goal.task != self.task or goal.language is not Language.EQL:
                continue
            read = self._read_(goal=goal)
            self._use_as_written_(goal=goal, read=read)
            if read is None:
                continue
            read = without_known_parts(goal=read)
            if isinstance(read, Known):
                self.disagreements["goals that are always the same"] += 1
                continue
            readable.append((goal, read))
        records = RecordOfFacts(
            name=f"Record{self.task}",
            facts=sorted({fact for _, read in readable for fact in read.facts()}),
        )
        rows = [
            records.record(kitchen=number, situation=kitchen)
            for number, kitchen in enumerate(self.kitchens)
        ]
        stored = StoredWorkshop(parts=rows, classes=[records.record_type])
        drawn = [self._draw_(facts=records.facts) for _ in range(self.samples)]
        for goal, read in readable:
            self._use_spelled_out_(
                goal=goal,
                read=read,
                records=records,
                rows=rows,
                stored=stored,
                model=self._model_(records=records),
                drawn=drawn,
            )
        self._compare_pairs_(goals=readable, records=records, drawn=drawn)
        return {
            "counts": {key: dict(value) for key, value in self.counts.items()},
            "two uses": dict(self.disagreements),
            "seconds": dict(self.spent),
            "examples": self.examples,
        }

    def _read_(self, *, goal: ExistingGoal) -> Condition | None:
        """
        :param goal: A goal.
        :return: It in the common form, ``None`` where our reader stops.
        """
        try:
            return goal.read(start=self.house.start)
        except Exception:
            return None

    def _highest_(self, *, fact: Fact) -> float:
        """
        :param fact: A fact with a number.
        :return: The highest value the model gives it.
        """
        return {"tilt": 180.0, "height": 1.5}.get(fact.relation, 1.0)

    def _draw_(self, *, facts: list[Fact]) -> dict[Fact, Any]:
        """
        :param facts: Some facts.
        :return: A value for each, drawn without EQL.
        """
        return {
            fact: self.dice.random() < 0.5
            if fact.relation.is_true_or_false
            else self.dice.uniform(0, self._highest_(fact=fact))
            for fact in facts
        }

    def _model_(self, *, records: RecordOfFacts) -> ProbabilisticBackend:
        """
        :param records: The class of the records.
        :return: Every value equally likely and without influence on the others.
        """
        circuit = ProbabilisticCircuit()
        root = ProductUnit(probabilistic_circuit=circuit)
        for fact, name in records.fields.items():
            full_name = f"{records.name}.{name}"
            if fact.relation.is_true_or_false:
                truth = variable_from_name_and_type(full_name, bool)
                chances = MissingDict(float)
                for element in truth.domain.simple_sets:
                    chances[hash(element)] = 0.5
                unit = SymbolicDistribution(variable=truth, probabilities=chances)
            else:
                unit = UniformDistribution(
                    variable=Continuous(name=full_name),
                    interval=closed(0, self._highest_(fact=fact)).simple_sets[0],
                )
            root.add_subcircuit(subcircuit=leaf(unit, circuit))
        return ProbabilisticBackend(
            model_registry=DictRegistry(models={records.record_type: circuit})
        )


def _one_of(*, place: Any, values: Any) -> Any:
    """
    :param place: A variable of the event.
    :param values: The values the event allows for it.
    :return: One of them.
    """
    if not place.is_numeric:
        return bool(next(iter(values.simple_sets)).element)
    lowest, highest = values.simple_sets[0].lower, values.simple_sets[0].upper
    if math.isinf(lowest):
        lowest = min(highest, 0.0) - 1
    if math.isinf(highest):
        highest = lowest + 1
    return (lowest + highest) / 2


def _rightness(*, right: bool) -> str:
    """
    :param right: Whether what was found is as it should be.
    :return: It as a word.
    """
    return "right" if right else "wrong"


# %% all tasks


def look_at(task: str) -> dict[str, Any]:
    """
    :param task: The name of a task.
    :return: What came of its goals.
    """
    return TaskGoals(task=task).look()


def main() -> None:
    """
    Looks at every task and writes the sums.
    """
    goals = ExistingGoals(folder=WRITTEN / "second_check").goals
    tasks = sys.argv[1:] or sorted({goal.task for goal in goals})
    total: dict[str, Counter] = {}
    two_uses, seconds = Counter(), Counter()
    examples: dict[str, str] = {}
    with ProcessPoolExecutor(4, max_tasks_per_child=1) as workers:
        for found in workers.map(look_at, tasks):
            for key, value in found["counts"].items():
                total.setdefault(key, Counter()).update(value)
            two_uses.update(found["two uses"])
            seconds.update(found["seconds"])
            for key, value in found["examples"].items():
                examples.setdefault(key, value)
    print(
        json.dumps(
            {
                "counts": {
                    key: {
                        name: number for name, number in value.most_common() if number
                    }
                    for key, value in sorted(total.items())
                },
                "two uses of one goal": dict(two_uses),
                "seconds in all": {
                    key: round(value, 1) for key, value in sorted(seconds.items())
                },
                "first example of each outcome": dict(sorted(examples.items())),
            },
            indent=1,
        )
    )


if __name__ == "__main__":
    main()
