"""
Checks that the video and the slides of costly tries show the counted runs and the saved
numbers.

The expected values are counted from the result files by the reading an independent
judge used, not by the code that draws the pictures. In the folder ``experiments``, with
``costly_tries`` on the path:

MUJOCO_GL=egl python -m pytest --noconftest costly_tries/video/test_video.py
"""

from __future__ import annotations

import gzip
import json
import re
from collections import Counter
from hashlib import sha256
from math import comb
from pathlib import Path

import numpy as np
import pytest
from actions import Action, Repair
from cases import Task
from experiment_videos.scene_choice import SceneRole
from experiment_videos.story import Chapter
from judge_checks import CountedCase, read_counted, results_path
from recount import judge_actions

from costly_tries.video.look import ArmShapes
from costly_tries.video.measures import Measures
from costly_tries.video.panels import FilmMaker
from costly_tries.video.story import CostlyTriesStory
from costly_tries.video.words import MethodName, describe_repair

# %% what is expected, read by the judge's code


@pytest.fixture(scope="module")
def counted() -> list[CountedCase]:
    """
    :return: All counted cases.
    """
    return [case for task in Task for case in read_counted(task=task)]


def read_results(*, name: str) -> list[dict]:
    """
    :return: The cases of a result file.
    """
    with gzip.open(results_path(name=f"{name}.json.gz")) as file:
        return json.load(file)["cases"]


def count(
    *, counted: list[CountedCase], method: MethodName, cost: str = "600"
) -> Counter[str]:
    """
    :return: How the cases ended for a method.
    """
    return Counter(case.endings[cost, "0", method] for case in counted)


def find_solved(*, counted: list[CountedCase], method: MethodName) -> np.ndarray:
    """
    :return: Whether a method solved each case with one try left.
    """
    return np.array(
        [case.endings["600", "0", method] == "solved" for case in counted], dtype=int
    )


def count_tested() -> int:
    """
    :return: In how many cases the saved plan of the testing robot begins with a test, with
        one try left.
    """
    return sum(
        not decision["cost600_price0"][MethodName.TESTS]["actions"][0].startswith("try")
        for task in Task
        for decision in json.loads(
            results_path(name=f"counted_{task}_decisions.json").read_text()
        ).values()
        if decision["cost600_price0"][MethodName.TESTS]["actions"]
    )


def list_numbers(*, chapter: Chapter) -> list[str]:
    """
    :return: Every number said in a chapter.
    """
    said = " ".join(line.written for line in chapter.lines)
    return re.findall(r"\d+(?:\.\d+)?", said)


# %% what is shown


@pytest.fixture(scope="module")
def films(tmp_path_factory: pytest.TempPathFactory) -> FilmMaker:
    """
    :return: The maker of the films, without the shapes of the arm, which no check needs.
    """
    folder = tmp_path_factory.mktemp("pictures")
    return FilmMaker(
        picture_folder=folder, arm_shapes=ArmShapes(folder=Path("not_drawn"))
    )


@pytest.fixture(scope="module")
def story(films: FilmMaker) -> CostlyTriesStory:
    """
    :return: The story, with the runs already simulated.
    """
    told = CostlyTriesStory(
        picture_folder=films.picture_folder, arm_shapes=films.arm_shapes
    )
    told.films = films
    return told


@pytest.fixture(scope="module")
def measures(films: FilmMaker) -> Measures:
    """
    :return: The numbers the pictures show.
    """
    return films.measures


@pytest.fixture(params=list(SceneRole))
def role(request: pytest.FixtureRequest) -> SceneRole:
    """
    :return: Why a case is shown.
    """
    return request.param


@pytest.fixture(
    params=[MethodName.SYMPTOM_ORDER, MethodName.TESTS, MethodName.SOURCE_GIVEN]
)
def method(request: pytest.FixtureRequest) -> MethodName:
    """
    :return: A method shown side by side with the others.
    """
    return request.param


# %% the scenes


def test_the_scenes_are_the_ones_the_written_rule_draws(films: FilmMaker) -> None:
    pools: dict[str, list[tuple[str, str]]] = {"both": [], "neither": [], "one": []}
    for task in Task:
        names = json.loads(
            results_path(name=f"counted_{task}_decisions.json").read_text()
        )
        cases = read_counted(task=task)
        for case, tree in zip(
            cases,
            [item for item in films.measures.trees if item.case.task is task],
            strict=True,
        ):
            assert tree.case.identifier in names
            solved = {
                case.endings["600", "0", method] == "solved"
                for method in (MethodName.SOURCE_GIVEN, MethodName.SYMPTOM_ORDER)
            }
            pool = (
                "one" if len(solved) == 2 else "both" if True in solved else "neither"
            )
            pools[pool].append((films.measures.runs.name_tree(tree=tree), task))
    first = draw(pool=pools["both"], role=SceneRole.TYPICAL_SUCCESS)
    others = [item for item in pools["neither"] if item[1] != first[1]]
    expected = {
        SceneRole.TYPICAL_SUCCESS: (first[0], len(pools["both"])),
        SceneRole.TYPICAL_FAILURE: (
            draw(pool=others, role=SceneRole.TYPICAL_FAILURE)[0],
            len(others),
        ),
        SceneRole.METHODS_DIFFER: (
            draw(pool=pools["one"], role=SceneRole.METHODS_DIFFER)[0],
            len(pools["one"]),
        ),
    }
    assert {
        role: (scene.case_name, scene.pool_size) for role, scene in films.scenes.items()
    } == expected


def draw(*, pool: list[tuple[str, str]], role: SceneRole) -> tuple[str, str]:
    """
    :return: The case with the smallest lot, with its task.
    """
    return min(
        pool, key=lambda item: sha256(f"3001|{role}|{item[0]}".encode()).hexdigest()
    )


# %% the runs


def read_decision(
    *, films: FilmMaker, role: SceneRole, method: MethodName
) -> list[str]:
    """
    :return: The saved actions of a method on the case of a scene.
    """
    tree = films.measures.runs.find_tree(case_name=films.scenes[role].case_name)
    path = results_path(name=f"counted_{tree.case.task}_decisions.json")
    decisions = json.loads(path.read_text())[tree.case.identifier]
    return decisions["cost600_price0"][method]["actions"]


def test_a_shown_run_does_and_measures_what_the_counted_one_did(
    films: FilmMaker, role: SceneRole, method: MethodName
) -> None:
    replay = films.find_replay(role=role, method=method)
    assert list(replay.action_labels) == read_decision(
        films=films, role=role, method=method
    )
    assert replay.equals_counted_run


def test_the_rule_on_the_screen_is_the_one_behind_the_repair(
    films: FilmMaker, role: SceneRole, method: MethodName
) -> None:
    teller = films.make_teller(replay=films.find_replay(role=role, method=method))
    saved = read_decision(films=films, role=role, method=method)
    assert teller.expected_try == saved[-1]


def test_the_repairs_on_the_screen_are_the_ones_done(
    films: FilmMaker, role: SceneRole, method: MethodName
) -> None:
    replay = films.find_replay(role=role, method=method)
    words = films.make_panel(replay=replay).notes[-1].action_words
    done = Action.from_label(
        label=read_decision(films=films, role=role, method=method)[-1]
    ).repairs
    named = {repair for repair in Repair if describe_repair(repair=repair) in words}
    assert named == set(done)


def test_the_ending_on_the_screen_is_the_counted_one(
    films: FilmMaker, counted: list[CountedCase], role: SceneRole, method: MethodName
) -> None:
    replay = films.find_replay(role=role, method=method)
    number = [
        films.measures.runs.name_tree(tree=tree) for tree in films.measures.trees
    ].index(films.scenes[role].case_name)
    ending = films.make_panel(replay=replay).ending
    assert ending.ending == counted[number].endings["600", "0", method]


def test_a_test_on_the_screen_tells_the_saved_value_and_limit(films: FilmMaker) -> None:
    for role in SceneRole:
        replay = films.find_replay(role=role, method=MethodName.TESTS)
        notes = films.make_panel(replay=replay).notes
        teller = films.make_teller(replay=replay)
        told = [note for note in notes if "Last test" in note.reason_words]
        for report, note in zip(teller.test_reports, told):
            assert teller.tell_measured(report=report) in note.reason_words
            value = float(re.search(r"(\d+\.\d) (?:mm|N)", note.reason_words)[1])
            assert any(
                abs(abs(saved) - value) <= 0.051
                for saved in read_numbers(content=report)
            )


def read_numbers(*, content: object) -> list[float]:
    """
    :return: The numbers of a saved report.
    """
    return [float(item) for item in re.findall(r"-?\d+\.\d+(?:e-?\d+)?", str(content))]


# %% the numbers


def test_every_counted_case_is_used(
    counted: list[CountedCase], measures: Measures
) -> None:
    assert len(measures.trees) == len(counted) == 212


def test_the_bars_are_the_counted_endings(
    counted: list[CountedCase], measures: Measures
) -> None:
    for method in set(MethodName) - {MethodName.LANGUAGE_MODEL}:
        shown = measures.count_endings(method=method)
        expected = count(counted=counted, method=method)
        assert (shown.solved, shown.damaged, shown.left_open) == (
            expected["solved"],
            expected["damaged"],
            expected["open"],
        )


def test_the_bar_of_the_language_model_is_its_counted_endings(
    measures: Measures,
) -> None:
    expected: Counter[str] = Counter()
    for task in Task:
        answers = json.loads(
            results_path(name=f"counted_{task}_language_model.json").read_text()
        )["600"][MethodName.LANGUAGE_MODEL]
        for case in read_results(name=f"counted_{task}"):
            expected[
                judge_actions(
                    reports={tuple(item["sequence"]): item for item in case["reports"]},
                    actions=answers[case["case"]["identifier"]]["actions"],
                    cost=600.0,
                )
            ] += 1
    shown = measures.count_endings(method=MethodName.LANGUAGE_MODEL)
    assert (shown.solved, shown.damaged) == (expected["solved"], expected["damaged"])


def test_the_curves_are_the_counted_endings(
    counted: list[CountedCase], story: CostlyTriesStory
) -> None:
    figure = story.tell_costs().figure
    methods = {method.words: method for method in MethodName}
    for curve in figure.curves:
        expected = [
            count(counted=counted, method=methods[curve.method_words], cost=cost)[
                "solved"
            ]
            for cost in ("0", "30", "60", "120", "180", "240", "300", "450", "600")
        ]
        assert list(curve.values) == expected


def test_the_lead_and_its_range_are_the_counted_ones(
    counted: list[CountedCase], story: CostlyTriesStory
) -> None:
    told, rule, tests = (
        find_solved(counted=counted, method=method)
        for method in (
            MethodName.SOURCE_GIVEN,
            MethodName.SYMPTOM_ORDER,
            MethodName.TESTS,
        )
    )
    is_told = np.array([case.is_told for case in counted])
    leads = story.tell_lead().figure.leads
    for shown, differences in zip(
        leads, (told - rule, (told - rule)[is_told], tests - rule)
    ):
        assert shown.points == pytest.approx(differences.mean() * 100)
        drawn = (
            np.random.default_rng(5)
            .choice(differences, (20000, differences.size))
            .mean(axis=1)
        )
        low, high = np.percentile(drawn, [2.5, 97.5]) * 100
        assert shown.low == pytest.approx(low, abs=0.6)
        assert shown.high == pytest.approx(high, abs=0.6)


def test_with_a_price_for_damage_the_smallest_lead_is_shown(
    counted: list[CountedCase], story: CostlyTriesStory
) -> None:
    worth = {"solved": 1, "damaged": -1, "open": 0}
    leads = [
        np.mean(
            [
                worth[case.endings["600", "1", MethodName.SOURCE_GIVEN]]
                - worth[case.endings["600", "1", rival]]
                for case in counted
            ]
        )
        * 100
        for rival in story.simple_rivals
    ]
    assert story.find_smallest_lead_with_price().points == pytest.approx(min(leads))


def test_with_a_price_for_damage_the_rule_robot_is_compared_too(
    counted: list[CountedCase], story: CostlyTriesStory
) -> None:
    worth = {"solved": 1, "damaged": -1, "open": 0}
    told, rule = (
        np.mean([worth[case.endings["600", "1", method]] for case in counted]) * 100
        for method in (MethodName.SOURCE_GIVEN, MethodName.SYMPTOM_ORDER)
    )
    assert story.tell_lead().figure.leads[3].points == pytest.approx(told - rule)


def test_slow_motions_solve_no_case_with_a_heavy_cup(
    counted: list[CountedCase], measures: Measures
) -> None:
    heavy = [case for case in counted if "overfull" in case.sources]
    slow = {
        ending
        for case in heavy
        for label, ending in case.single_tries.items()
        if "move_slowly" in label
    }
    assert "solved" not in slow
    assert measures.count_heavy_cups_solved_slowly() == (0, len(heavy))


# %% what is said


def test_every_number_said_is_counted_from_the_results(
    counted: list[CountedCase], story: CostlyTriesStory
) -> None:
    told, rule, tests = (
        count(counted=counted, method=method)
        for method in (
            MethodName.SOURCE_GIVEN,
            MethodName.SYMPTOM_ORDER,
            MethodName.TESTS,
        )
    )
    solved_told = find_solved(counted=counted, method=MethodName.SOURCE_GIVEN)
    solved_rule = find_solved(counted=counted, method=MethodName.SYMPTOM_ORDER)
    ahead = int((solved_told - solved_rule).sum())
    untold = sum(
        int(one - other)
        for case, one, other in zip(counted, solved_told, solved_rule)
        if not case.is_told
    )
    gaps = [
        count(counted=counted, method=MethodName.SOURCE_GIVEN, cost=cost)["solved"]
        - max(
            count(counted=counted, method=rival, cost=cost)["solved"]
            for rival in story.simple_rivals
        )
        for cost in ("0", "30", "60", "120", "180", "240", "300", "450")
    ]
    rule_gaps = [
        count(counted=counted, method=MethodName.SOURCE_GIVEN, cost=cost)["solved"]
        - count(counted=counted, method=MethodName.SYMPTOM_ORDER, cost=cost)["solved"]
        for cost in ("0", "30", "60", "120", "180", "240", "300", "450", "600")
    ]
    broken_told = count(counted=counted, method=MethodName.SOURCE_GIVEN, cost="0")[
        "damaged"
    ]
    broken = [
        count(counted=counted, method=rival, cost="0")["damaged"]
        for rival in story.simple_rivals
    ]
    cases = str(len(counted))
    practice = str(sum(len(read_results(name=f"tuning_{task}")) for task in Task))
    lead = story.tell_lead().figure.leads[0]
    expected = {
        story.tell_practice: [practice, cases],
        story.tell_success: [str(int((solved_told & solved_rule).sum())), cases],
        story.tell_endings: [
            cases,
            *map(str, (told["solved"], rule["solved"], tests["solved"])),
            str(count_tested()),
            *map(str, (rule["damaged"], told["damaged"], tests["damaged"])),
        ],
        story.tell_costs: [
            str(max(gaps)),
            str(min(rule_gaps)),
            str(max(rule_gaps)),
            *map(str, (broken_told, min(broken), max(broken))),
        ],
        story.tell_lead: [
            str(ahead),
            f"{ahead / len(counted) * 100:.1f}",
            "100",
            f"{lead.low:.1f}",
            f"{lead.high:.1f}",
            "9",
        ],
        story.tell_judge: ["16", str(untold), str(ahead)],
    }
    for tell, numbers in expected.items():
        assert list_numbers(chapter=tell()) == numbers
    silent = [
        story.tell_problem(),
        story.tell_causes(),
        story.tell_methods(),
        story.tell_difference(),
        story.tell_failure(),
        story.tell_moment_of_failure(),
        story.tell_answer(),
    ]
    assert [list_numbers(chapter=chapter) for chapter in silent] == [[]] * len(silent)


def test_the_chance_of_the_split_is_exact(
    counted: list[CountedCase], measures: Measures
) -> None:
    difference = find_solved(
        counted=counted, method=MethodName.SOURCE_GIVEN
    ) - find_solved(counted=counted, method=MethodName.SYMPTOM_ORDER)
    ahead, behind = int((difference == 1).sum()), int((difference == -1).sum())
    assert measures.cases_ahead == (ahead, behind)
    total = ahead + behind
    chance = 2 * sum(comb(total, item) for item in range(behind + 1)) / 2**total
    assert measures.chance_of_lead == pytest.approx(chance)
    assert measures.corrected_chance == pytest.approx(9 * chance)


def test_the_story_says_that_the_result_is_not_firm(story: CostlyTriesStory) -> None:
    said = " ".join(line.written for line in story.tell_lead().lines)
    assert "not a proof" in said


# %% the speed


def test_a_film_that_runs_faster_than_the_run_says_so(story: CostlyTriesStory) -> None:
    for film in story.tell().films:
        expected = (
            "Real speed" if film.speed == 1 else f"Shown {film.speed:g} times faster"
        )
        assert film.speed_words == expected
