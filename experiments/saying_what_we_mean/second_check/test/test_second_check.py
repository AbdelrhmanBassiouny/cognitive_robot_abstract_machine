"""
Tests of the second check for room that need neither the simulator nor a language model.

PYTHONPATH=. python -m pytest --confcutdir=. second_check/test
"""

from __future__ import annotations

import json
import sys
from dataclasses import asdict
from pathlib import Path

import pytest

sys.path[:0] = [str(Path(__file__).parents[2]), str(Path(__file__).parents[1])]

from count import Count, Name, SavedRun
from drawn_recipes import drawn_recipes
from drawn_task import DrawnTask, LotJudge, Lottery, Variant, Wish, WishKind, pairs_of
from free_choices import ChoiceSort, FreeChoice
from recipes import Kind
from run_check import PlannedRun, Runner
from situation import EndState, Place, Situation, Thing
from solving import Solution, ThriftyModel
from ways import House
from written_goals import Language, WrittenGoals

# %% a small kitchen


def make_kitchen(
    *,
    cup_touches: str = "cabinet",
    cup_inside: str = "",
    tilt: float = 0.0,
    gap: float = 1.0,
    door: float = 0.0,
    cup: str = "cup",
    distance: float = 0.4,
) -> Situation:
    """
    :param cup_touches: What the cup stands on.
    :param cup_inside: The part of the cabinet it is in.
    :param tilt: How far it is tipped.
    :param gap: How far it is from the plate.
    :param door: How far the door is open.
    :param cup: What the cup is called.
    :param distance: How far it was moved.
    :return: A kitchen with a cup, a plate and a cabinet.
    """
    things = [
        Thing(
            name=name,
            x=0.0,
            y=0.0,
            height_above_floor=0.9,
            radius=0.1,
            tilt=tilt if name == cup else 0.0,
            touching=[cup_touches] if name == cup else ["counter"],
            inside=[cup_inside] if name == cup and cup_inside else [],
            gap_to={other: gap, "cabinet": 0.0},
            centre_distance_to={other: gap},
            moved=distance if name == cup else 0.0,
        )
        for name, other in ((cup, "plate"), ("plate", cup))
    ]
    return Situation(
        things=things, places=[Place(name="cabinet", openings={"door": door})]
    )


def make_house(*, cup: str = "cup") -> House:
    """
    :param cup: What the cup is called.
    :return: A house that was left in eight ways; its check wants the cup in the cabinet.
    """
    ends = []
    for number in range(8):
        is_right = number < 5
        kitchen = make_kitchen(
            cup=cup,
            cup_touches="cabinet" if is_right else "counter",
            cup_inside=f"cabinet, shelf {number % 2 + 1}" if is_right else "",
            tilt=90.0 * (number == 4),
            gap=0.05 if number in (0, 1) else 0.4,
            door=float(number in (1, 2)),
        )
        ends.append(
            EndState(
                name=f"way {number}",
                kind=Kind.DONE if is_right else Kind.ALMOST,
                situation=kitchen,
                accepted=is_right,
                simulator_positions=[],
            )
        )
    return House(
        task="PutCupAway",
        seed=1,
        instruction="Put the cup away.",
        start=make_kitchen(cup=cup, cup_touches="counter"),
        end_states=ends,
        names={"obj": cup, "dish": "plate", "cab": "cabinet"},
        check="def _check_success(self):\n    return True\n",
    )


@pytest.fixture
def houses() -> tuple[House, House]:
    """
    :return: Two houses of one task whose cups have different names.
    """
    return make_house(), make_house(cup="mug")


# %% goals in two languages


@pytest.fixture
def kitchens() -> list[Situation]:
    """
    :return: Kitchens that between them make every goal true once and false once.
    """
    return [
        make_kitchen(cup_inside="cabinet, shelf 1", gap=0.01, distance=2.0),
        make_kitchen(cup_touches="floor", tilt=170.0, door=1.0),
    ]


@pytest.mark.parametrize("language", list(Language))
def test_both_languages_decide_alike(
    language: Language, kitchens: list[Situation]
) -> None:
    text = Path(__file__).with_name(f"{language.lower()}_goals.md").read_text()
    outcome = WrittenGoals.from_answer(text=text, language=language).decide(
        ends=kitchens
    )
    assert outcome.error == ""
    assert outcome.verdicts == {
        "meaning_1": [True, False],
        "meaning_2": [False, True],
        "meaning_3": [True, False],
        "meaning_4": [True, False],
        "meaning_5": [False, True],
        "meaning_7": [False, True],
        "meaning_6": outcome.verdicts["meaning_6"],
    }
    assert outcome.verdicts["meaning_6"][1] is None
    assert set(outcome.problems) == {"meaning_6"}
    is_read_back = language is Language.EQL
    assert set(outcome.sentences) == (
        set(outcome.verdicts) - {"meaning_6"} if is_read_back else set()
    )


def test_reply_without_code_is_an_error(kitchens: list[Situation]) -> None:
    goals = WrittenGoals.from_answer(text="I cannot.", language=Language.PYTHON)
    outcome = goals.decide(ends=kitchens)
    assert outcome.error and outcome.verdicts == {}


# %% houses


def test_house_survives_saving(houses: tuple[House, House], tmp_path: Path) -> None:
    houses[0].save(tmp_path / "house.json.gz")
    loaded = House.load(tmp_path / "house.json.gz")
    assert asdict(loaded) == asdict(houses[0])


def test_practice_house_uses_the_scored_names(houses: tuple[House, House]) -> None:
    scored, asked = houses
    renamed = asked.with_names_of(scored)
    assert renamed.names == scored.names
    first, same = renamed.end_states[0], scored.end_states[0]
    assert first.situation.to_json() == same.situation.to_json()


# %% wishes


def test_settled_choice(houses: tuple[House, House]) -> None:
    choice = FreeChoice(sort=ChoiceSort.PART, thing="obj", other="cabinet, shelf 1")
    met = [
        choice.is_met(situation=state.situation, names=houses[0].names)
        for state in houses[0].end_states
    ]
    assert met == [True, False, True, False, True, False, False, False]
    assert (
        choice.describe(names=houses[0].names)
        == "the cup is in this part: cabinet, shelf 1"
    )


def make_wish(*, kind: WishKind, verdicts: str, chance: float) -> Wish:
    """
    :param kind: The kind of the wish.
    :param verdicts: "1" or "0" for each of its kitchens, scored and asked alike.
    :param chance: How likely it is.
    :return: The wish.
    """
    said = {f"way {number}": digit == "1" for number, digit in enumerate(verdicts)}
    return Wish(kind=kind, words=verdicts, chance=chance, scored=said, practice=said)


def test_two_changes_ask_for_both() -> None:
    wishes = [
        make_wish(kind=WishKind.ADDED, verdicts="1100", chance=0.5),
        make_wish(kind=WishKind.FREE, verdicts="1010", chance=0.2),
        make_wish(kind=WishKind.FREE, verdicts="1110", chance=0.3),
    ]
    [pair] = pairs_of(wishes=wishes)
    assert list(pair.scored.values()) == [True, False, False, False]
    assert pair.chance == pytest.approx(0.1)


def test_yardstick_uses_the_chances_of_the_lot() -> None:
    judge = LotJudge(
        people=[
            make_wish(kind=WishKind.ADDED, verdicts="1100", chance=0.9),
            make_wish(kind=WishKind.FREE, verdicts="1010", chance=0.1),
        ],
        mishaps=frozenset(),
    )
    counted = frozenset({"way 1", "way 2"})
    assert judge.decide(heard={}, counted=counted) == {"way 1": True, "way 2": False}
    assert judge.decide(heard={"way 1": False}, counted=counted) == {
        "way 1": False,
        "way 2": True,
    }


# %% the two halves


@pytest.mark.parametrize("recipe", drawn_recipes(), ids=lambda recipe: recipe.task)
def test_no_way_is_both_scored_and_asked_about(recipe: object) -> None:
    scored, asked = recipe.halves()
    assert not {way.steps for way in scored} & {way.steps for way in asked}
    assert len(scored) + len(asked) == len(recipe.variations())


# %% a whole run


@pytest.fixture
def prepared(houses: tuple[House, House], tmp_path: Path) -> Path:
    """
    :return: A folder with two houses and the drawn task.
    """
    for number, house in enumerate(houses, start=1):
        house.save(tmp_path / "houses" / f"PutCupAway_{number}.json.gz")
    published = Lottery(recipe=drawn_recipes()[0], houses=houses).published()
    DrawnTask(
        task="PutCupAway",
        drawn={Variant.PUBLISHED: published},
        main=Variant.PUBLISHED,
        wishes=[published],
    ).save(path=tmp_path / "tasks" / "PutCupAway.json.gz")
    return tmp_path


@pytest.mark.parametrize("solution", list(Solution))
def test_every_method_saves_a_run(solution: Solution, prepared: Path) -> None:
    runner = Runner(
        model=ThriftyModel(
            client=str(Path(__file__).with_name("fake_client.py")),
            name="nobody",
            folder=prepared / "answers",
        ),
        folder=prepared,
        target=prepared / "runs",
        commit="none",
    )
    planned = PlannedRun(solution=solution, case="PutCupAway", seed=1)
    runner.make(run=planned)
    run = SavedRun.load(folder=prepared / "runs" / planned.folder_name)
    assert len(run.decisions) == 8
    assert all(one["because"] for one in run.decisions)


# %% counting


def make_run(*, solution: str, case: str, said: str) -> SavedRun:
    """
    :param solution: The method.
    :param case: The task.
    :param said: Its decisions on two accepted kitchens, then on two refused ones, then on an
        accepted one with a mishap: "1" done, "0" not done, "-" nothing usable.
    :return: The run.
    """
    words = {"1": "done", "0": "not done", "-": "no usable answer"}
    decisions = [
        {
            "variant": "check changed",
            "decision": words[one],
            "accepted": number in (0, 1, 4),
            "has_mishap": number == 4,
        }
        for number, one in enumerate(said)
    ]
    outcome = {
        "main_variant": "check changed",
        "kinds": {"check changed": "one thing more is wanted"},
        "possible_wishes": {"check changed": 5},
        "tokens_written": 0,
    }
    record = {"solution": solution, "case": case, "seed": 1, "cost": 0.0}
    return SavedRun(
        name=f"{solution} {case}",
        record=record | {"outcome": outcome},
        decisions=decisions,
    )


def test_error_is_the_mean_of_both_sides_without_mishaps() -> None:
    run = make_run(solution=Name.JUDGE, case="A", said="1-110")
    assert run.shares(variant="check changed") == {
        "accepted": 1.0,
        "refused": 0.5,
        "both": 0.75,
    }


@pytest.mark.parametrize("wrong_tasks, passed", [(6, False), (7, True)])
def test_pass_rule_wants_errors_on_enough_tasks(wrong_tasks: int, passed: bool) -> None:
    runs = []
    for number in range(10):
        case = f"task {number}"
        said = "01001" if number < wrong_tasks else "11001"
        runs += [
            make_run(solution=Name.JUDGE, case=case, said=said),
            make_run(solution=Name.PYTHON, case=case, said="00111"),
            make_run(solution=Name.KNOWS_ASKED, case=case, said="11001"),
        ]
    room = Count(runs=runs).pass_rule()
    assert room["better_of_both"] == Name.JUDGE
    assert room["tasks_with_an_error"] == wrong_tasks
    assert room["passed"] is passed
    assert json.dumps(room)
