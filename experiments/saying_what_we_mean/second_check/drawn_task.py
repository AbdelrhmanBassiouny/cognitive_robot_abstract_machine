"""
Draws by lot what the person of each drawn task means beyond the order, and saves the
task with every wish that could have been drawn.

PYTHONPATH=. python second_check/drawn_task.py <folder of houses> <folder of tasks>
"""

from __future__ import annotations

import gzip
import json
import random
import sys
from dataclasses import asdict, dataclass, replace
from enum import StrEnum
from pathlib import Path

from drawn_recipes import WideRecipe, drawn_recipes
from free_choices import every_free_choice
from hidden_changes import AddedDemand, ChangeKind, every_change
from language_model import LanguageModel
from questions import Dialogue
from recipes import Put
from reachable import KnowingJudge
from situation import TaskStates
from ways import House

# %% wishes


class WishKind(StrEnum):
    """
    The kinds of hidden wishes.
    """

    PUBLISHED = "as published"
    NUMBER = "another number"
    ADDED = "one thing more is wanted"
    FREE = "a free choice is settled"
    TWO = "two of these at once"


@dataclass(kw_only=True, frozen=True)
class Wish:
    """
    What a person may mean, and what they would say of every kitchen.
    """

    kind: str
    """
    The kind of the wish.
    """

    words: str
    """
    What differs from the published check, in words.
    """

    chance: float
    """
    How likely the lot draws it.
    """

    scored: dict[str, bool]
    """
    What the person says of each scored end state.
    """

    practice: dict[str, bool]
    """
    What the person says of each practice kitchen.
    """


class Variant(StrEnum):
    """
    The versions of a task that are run.
    """

    PUBLISHED = "as published"
    CHECK_CHANGED = "check changed"
    CHOICE_SETTLED = "choice settled"
    TWO_CHANGES = "two changes"


# %% the yardstick


@dataclass(kw_only=True)
class LotJudge(KnowingJudge):
    """
    Decides as well as the answers allow, knowing every wish and its chance.
    """

    def chances(self, *, heard: dict[str, bool]) -> list[float]:
        """
        :param heard: By practice kitchen, what the person answered.
        :return: For each wish its chance after these answers.
        """
        agreeing = [
            wish.chance
            * all(wish.practice[name] is said for name, said in heard.items())
            for wish in self.people
        ]
        return [chance / sum(agreeing) for chance in agreeing]


# %% one task


@dataclass(kw_only=True)
class DrawnTask:
    """
    A drawn task with its two houses and the wishes drawn for it.
    """

    task: str
    """
    The name of the benchmark's class.
    """

    drawn: dict[str, Wish]
    """
    By the name of a variant, what the person means there.
    """

    main: str
    """
    The variant that counts for the pass rule.
    """

    wishes: list[Wish]
    """
    Every wish with one change that the lot could have drawn.
    """

    scored: House | None = None
    """
    The house whose end states are scored.
    """

    asked: House | None = None
    """
    The house that can be asked about.
    """

    @classmethod
    def load(cls, *, path: Path, houses: Path) -> DrawnTask:
        """
        :param path: The file :meth:`save` wrote.
        :param houses: The folder of the houses.
        :return: The task.
        """
        data = json.loads(gzip.decompress(path.read_bytes()))
        task = data["task"]
        scored = House.load(houses / f"{task}_1.json.gz")
        asked = House.load(houses / f"{task}_2.json.gz")
        return cls(
            task=task,
            main=data["main"],
            drawn={name: Wish(**wish) for name, wish in data["drawn"].items()},
            wishes=[Wish(**wish) for wish in data["wishes"]],
            scored=scored,
            asked=asked.with_names_of(scored),
        )

    def save(self, *, path: Path) -> None:
        """
        :param path: The file to write, without the houses.
        """
        path.parent.mkdir(parents=True, exist_ok=True)
        data = asdict(replace(self, scored=None, asked=None))
        text = json.dumps(data, ensure_ascii=False)
        path.write_bytes(gzip.compress(text.encode(), mtime=0))

    def wishes_for(self, *, variant: Variant) -> list[Wish]:
        """
        :param variant: A version of the task.
        :return: Every wish somebody who knows the rules has to reckon with there.
        """
        if variant is Variant.PUBLISHED:
            return [self.drawn[variant]]
        if variant is Variant.TWO_CHANGES:
            return pairs_of(wishes=self.wishes)
        return self.wishes

    def states(self, *, variant: Variant) -> tuple[TaskStates, TaskStates]:
        """
        :param variant: A version of the task.
        :return: The scored house and the one to ask about, with the verdicts of that
            person.
        """
        wish = self.drawn[variant]
        made = []
        for house, said in ((self.scored, wish.scored), (self.asked, wish.practice)):
            ends = [
                replace(state, accepted=said[state.name])
                for state in house.end_states
                if state.name in said
            ]
            made.append(
                TaskStates(
                    task=self.task,
                    seed=house.seed,
                    instruction=house.instruction,
                    start=house.start,
                    end_states=ends,
                    names=house.names,
                    check=house.check,
                )
            )
        return made[0], made[1]


# %% drawing


@dataclass(kw_only=True)
class Lottery:
    """
    Finds the wishes that fit a task and draws among them.
    """

    recipe: WideRecipe
    """
    How the task is done.
    """

    houses: tuple[House, House]
    """
    The scored house and the one to ask about.
    """

    least_turned: int = 2
    """
    How many scored verdicts a wish has to turn.
    """

    least_accepted: int = 2
    """
    How many scored end states without a mishap have to stay accepted.
    """

    least_refused: int = 3
    """
    How many scored end states have to be refused.
    """

    seed: int = 20261228
    """
    The lot.
    """

    def published(self) -> Wish:
        """
        :return: What the person of the published check says.
        """
        nobody = LanguageModel(client="", name="", folder=Path())
        practice = self._as_task_(house=self.houses[1])
        pool = Dialogue(
            model=nobody, task=self._as_task_(house=self.houses[0]), practice=practice
        ).pool()
        return Wish(
            kind=WishKind.PUBLISHED,
            words="nothing",
            chance=1.0,
            scored={state.name: state.accepted for state in self.houses[0].end_states},
            practice={state.name: state.accepted for state in pool},
        )

    def is_usable(self) -> bool:
        """
        :return: Whether enough scored end states are accepted and refused.
        """
        return self._leaves_enough_(said=self.published().scored, accepted=3)

    def fitting(self) -> list[Wish]:
        """
        :return: Every wish with one change that turns enough verdicts, with its chance: the lot
            draws the kind first, then the sort of the change, then the change.
        """
        found = [
            (group, wish)
            for group, wish in self._candidates_()
            if self._fits_(wish=wish)
        ]
        kinds = {wish.kind for _, wish in found}
        weighted = []
        for group, wish in found:
            groups = {name for name, other in found if other.kind == wish.kind}
            alike = [name for name, _ in found if name == group]
            chance = 1 / len(kinds) / len(groups) / len(alike)
            weighted.append(replace(wish, chance=chance))
        return weighted

    def draw(self, *, is_free_main: bool) -> DrawnTask:
        """
        :param is_free_main: Whether a settled choice is to be the wish that counts.
        :return: The task with the wishes the lot chose.
        """
        dice = random.Random(f"{self.seed} {self.recipe.task}")
        wishes = self.fitting()
        free = [wish for wish in wishes if wish.kind == WishKind.FREE]
        changed = [wish for wish in wishes if wish.kind != WishKind.FREE]
        drawn = {str(Variant.PUBLISHED): self.published()}
        for variant, group in (
            (Variant.CHECK_CHANGED, changed),
            (Variant.CHOICE_SETTLED, free),
        ):
            if group:
                [drawn[str(variant)]] = dice.choices(
                    group, weights=[wish.chance for wish in group]
                )
        pairs = [
            pair
            for pair in pairs_of(wishes=wishes)
            if self._fits_(wish=pair)
            and self._leaves_enough_(said=pair.scored, accepted=self.least_accepted)
        ]
        if pairs:
            [drawn[str(Variant.TWO_CHANGES)]] = dice.choices(
                pairs, weights=[pair.chance for pair in pairs]
            )
        is_free = bool(free) and (is_free_main or not changed)
        return DrawnTask(
            task=self.recipe.task,
            drawn=drawn,
            main=Variant.CHOICE_SETTLED if is_free else Variant.CHECK_CHANGED,
            wishes=wishes,
        )

    @staticmethod
    def _as_task_(*, house: House) -> TaskStates:
        """
        :param house: A house.
        :return: It with the verdicts of the published check.
        """
        return TaskStates(
            task=house.task,
            seed=house.seed,
            instruction=house.instruction,
            start=house.start,
            end_states=house.end_states,
        )

    def _candidates_(self) -> list[tuple[str, Wish]]:
        """
        :return: Every wish with one change, with the sort of its change.
        """
        base = self.published()
        puts = [step for step in self.recipe.steps if isinstance(step, Put)]
        moved = [step.thing for step in puts]
        found = []
        for words, verdicts in self.houses[0].other_numbers.items():
            both = [
                dict(
                    zip(
                        [state.name for state in house.end_states],
                        house.other_numbers[words],
                        strict=True,
                    )
                )
                for house in self.houses
            ]
            practice = {name: both[1][name] for name in base.practice}
            wish = replace(
                base,
                kind=WishKind.NUMBER,
                words=words,
                scored=both[0],
                practice=practice,
            )
            found.append((words, wish))
        for demand in AddedDemand:
            if demand is AddedDemand.NONE:
                continue
            met = [
                {
                    state.name: demand.is_met(
                        situation=state.situation,
                        moved=frozenset(
                            house.names[thing]
                            for thing in moved
                            if thing in house.names
                        ),
                    )
                    for state in house.end_states
                }
                for house in self.houses
            ]
            found.append(
                (
                    str(demand),
                    self._besides_(
                        base=base, kind=WishKind.ADDED, words=str(demand), met=met
                    ),
                )
            )
        for choice in every_free_choice(
            houses=list(self.houses), moved=moved, targets=self.recipe.targets
        ):
            met = [
                {
                    state.name: choice.is_met(
                        situation=state.situation, names=house.names
                    )
                    for state in house.end_states
                }
                for house in self.houses
            ]
            words = choice.describe(names=self.houses[0].names)
            wish = self._besides_(base=base, kind=WishKind.FREE, words=words, met=met)
            found.append((choice.sort.name, wish))
        return found

    @staticmethod
    def _besides_(
        *, base: Wish, kind: WishKind, words: str, met: list[dict[str, bool]]
    ) -> Wish:
        """
        :param base: What the published check says.
        :param kind: The kind of the wish.
        :param words: What is wanted besides.
        :param met: For both houses, whether it is met in each end state.
        :return: The wish for both together.
        """
        return replace(
            base,
            kind=kind,
            words=words,
            scored={name: said and met[0][name] for name, said in base.scored.items()},
            practice={
                name: said and met[1][name] for name, said in base.practice.items()
            },
        )

    def _fits_(self, *, wish: Wish) -> bool:
        """
        :param wish: A wish.
        :return: Whether it turns enough verdicts, one of them in a kitchen that can be asked
            about, and leaves both verdicts in both houses.
        """
        base = self.published()
        turned = [
            name for name in base.scored if wish.scored[name] != base.scored[name]
        ]
        askable = [
            name for name in base.practice if wish.practice[name] != base.practice[name]
        ]
        return (
            len(turned) >= self.least_turned
            and bool(askable)
            and any(wish.practice.values())
            and self._leaves_enough_(said=wish.scored, accepted=self.least_accepted)
        )

    def _leaves_enough_(self, *, said: dict[str, bool], accepted: int) -> bool:
        """
        :param said: What a person says of each scored end state.
        :param accepted: How many have to be accepted.
        :return: Whether enough are accepted without a mishap, and enough refused.
        """
        clean = {
            state.name
            for state in self.houses[0].end_states
            if not state.situation.mishaps()
        }
        right = sum(verdict and name in clean for name, verdict in said.items())
        wrong = sum(not verdict for verdict in said.values())
        return right >= accepted and wrong >= self.least_refused


def pairs_of(*, wishes: list[Wish]) -> list[Wish]:
    """
    :param wishes: Wishes with one change.
    :return: Every two of them of different kinds, both of which change something the other does
        not.
    """
    pairs = []
    for index, first in enumerate(wishes):
        for second in wishes[index + 1 :]:
            if first.kind == second.kind:
                continue
            scored = {
                name: said and second.scored[name]
                for name, said in first.scored.items()
            }
            if scored in (first.scored, second.scored):
                continue
            practice = {
                name: said and second.practice[name]
                for name, said in first.practice.items()
            }
            pairs.append(
                Wish(
                    kind=WishKind.TWO,
                    words=f"{first.words}; and {second.words}",
                    chance=first.chance * second.chance,
                    scored=scored,
                    practice=practice,
                )
            )
    return pairs


# %% all tasks


def draw_all(
    *, houses: Path, wanted: int = 20, seed: int = 20261229
) -> list[DrawnTask]:
    """
    :param houses: The folder of the houses.
    :param wanted: How many tasks are wanted.
    :param seed: Draws which tasks count with a settled choice, a third of them.
    :return: The first usable tasks in the order of the lot.
    """
    lotteries = []
    for recipe in drawn_recipes():
        paths = [houses / f"{recipe.task}_{number}.json.gz" for number in (1, 2)]
        if not all(path.exists() for path in paths):
            print(recipe.task, "has no houses")
            continue
        lottery = Lottery(
            recipe=recipe, houses=(House.load(paths[0]), House.load(paths[1]))
        )
        if not lottery.is_usable():
            print(recipe.task, "leaves too few accepted or refused end states")
        elif not lottery.fitting():
            print(recipe.task, "has no wish that fits")
        else:
            lotteries.append(lottery)
    lotteries = lotteries[:wanted]
    order = list(range(len(lotteries)))
    random.Random(seed).shuffle(order)
    free = set(order[: round(len(order) / 3)])
    return [
        lottery.draw(is_free_main=index in free)
        for index, lottery in enumerate(lotteries)
    ]


if __name__ == "__main__":
    for drawn in draw_all(houses=Path(sys.argv[1])):
        drawn.save(path=Path(sys.argv[2]) / f"{drawn.task}.json.gz")
        print(drawn.task, "| counts:", drawn.main, "|", len(drawn.wishes), "wishes")
        for variant, wish in drawn.drawn.items():
            print(
                "   ",
                variant,
                "|",
                wish.kind,
                "|",
                wish.words,
                "|",
                sum(wish.scored.values()),
                "of",
                len(wish.scored),
                "| asked",
                sum(wish.practice.values()),
                "of",
                len(wish.practice),
            )
