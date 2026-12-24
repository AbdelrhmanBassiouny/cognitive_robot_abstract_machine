"""
Checks that the workshop, the log and the solutions of the long run do what the protocol
says.
"""

from __future__ import annotations

import json
import shutil
from hashlib import sha256
from dataclasses import dataclass, field, replace
from pathlib import Path

import numpy as np
import pytest

from cases import Task
from earlier_failures import EarlierFailures
from exceptions import CannotRunError, RedrawnEndingDiffersError
from failures import Colour, Ending, Failure, ObjectKind, Outcome, Plan
from films import FilmedFailure
from language_model import LanguageModel, Usage
from long_run import Entry, LongRun, RunLog, SolutionName
from run_folders import RunFolder, SavedFile
from room import (
    CheckForRoom,
    Comparison,
    ExamPoints,
    ExamQuestion,
    InformedLearner,
    SizeOfTest,
)
from solutions import (
    Decision,
    Episode,
    LearnedTrees,
    Notes,
    RunPrompt,
    Solution,
    Trial,
)
from stored_workshop import StoredFailure
from workshop import Strength, Workshop
from workshop_facts import WorkshopFacts
from workshop_runs import SimulatedFailure

# %% fixtures


@dataclass(kw_only=True)
class ScriptedModel(LanguageModel):
    """
    Says what it is told to say and remembers what it was asked.
    """

    replies: list[str]
    """
    What it says, in order.
    """

    questions: list[str] = field(default_factory=list)
    """
    What it was asked, instructions included.
    """

    name: str = "scripted"
    effort: str = ""
    most_dollars: float = 0.0

    def ask(self, *, instructions: str, question: str, usage: Usage) -> str:
        self.questions.append(f"{instructions}\n{question}")
        return self.replies.pop(0)


def make_failure(*, number: int, is_exam: bool = False) -> StoredFailure:
    """
    :param number: Its number.
    :param is_exam: Whether it belongs to the exam.
    :return: A cup that only a harder grip helps, and that a slow motion breaks.
    """
    plans = Plan.available(task=Task.CUP)
    outcomes = {plan: Outcome.NOT_SOLVED for plan in plans}
    return StoredFailure(
        failure=Failure(
            number=number,
            kind=ObjectKind.CUP,
            colour=Colour.RED,
            ending=Ending.SLID_OUT,
            seen_at_x=600.0,
            seen_at_y=-100.0,
            seen_at_z=0.0,
            cameras_apart=4.0,
            fingers_off=1.0,
        ),
        outcomes=outcomes
        | {
            Plan.SQUEEZE: Outcome.SOLVED,
            Plan.SLOW: Outcome.BROKEN,
            Plan.CALL_A_PERSON: Outcome.CALLED,
        },
        seconds={},
        is_exam=is_exam,
        truth={"causes": {"slippery": 0.5}},
    )


@dataclass(kw_only=True)
class ScriptedSolution(Solution):
    """
    Chooses given plans in order and remembers how many failures it learned from.
    """

    plans: list[Plan]
    """
    The plans for the tries of one failure.
    """

    learned: int = 0
    """
    From how many failures it learned.
    """

    def decide(self, *, episode: Episode, is_exam: bool) -> Decision:
        return Decision(plan=self.plans[len(episode.trials)], because="scripted")

    def learn(self, *, episodes: list[Episode]) -> dict[str, int]:
        self.learned += len(episodes)
        return {}

    @property
    def memory(self) -> str:
        return str(self.learned)

    def restore(self, *, memory: str, episodes: list[Episode]) -> None:
        self.learned = int(memory)


# %% the workshop


def test_a_case_is_the_same_whenever_it_is_drawn():
    first, second = (
        Workshop(seed=5).draw(number=120, is_exam=False, attempt=1) for _ in range(2)
    )
    assert first == second


def test_stream_and_exam_do_not_share_cases():
    workshop = Workshop(seed=5)
    seeds = [
        {
            workshop.draw(number=number, is_exam=is_exam, attempt=0).case.seed
            for number in range(300)
        }
        for is_exam in (False, True)
    ]
    assert not seeds[0] & seeds[1]


@pytest.mark.parametrize("seed", range(20))
def test_third_period_turns_one_weak_and_one_strong_colour_around(seed: int):
    _, second, third = Workshop(seed=seed).periods
    for task in Task:
        changed = {
            (before, third.strengths[task][colour])
            for colour, before in second.strengths[task].items()
            if before is not third.strengths[task][colour]
        }
        assert changed == {
            (Strength.WEAK, Strength.STRONG),
            (Strength.STRONG, Strength.WEAK),
        }


def test_a_simulated_failure_repeats_exactly():
    drawn = Workshop(seed=5).draw(number=1, is_exam=False, attempt=0)
    first, second = (SimulatedFailure.simulate(circumstances=drawn) for _ in range(2))
    assert first == second


def test_stored_failure_survives_saving():
    stored = make_failure(number=3)
    found = StoredFailure.from_json(data=json.loads(json.dumps(stored.to_json())))
    assert found == stored


# %% films


@pytest.fixture(scope="module")
def filmed_failure() -> FilmedFailure:
    """
    :return: A really simulated failure, of which the last plan is filmed.
    """
    simulated = SimulatedFailure.draw(
        workshop=Workshop(seed=5), number=1, is_exam=False
    )
    return FilmedFailure(
        seed=5,
        stored=StoredFailure.from_simulation(simulated=simulated, is_exam=False),
        plans=[list(simulated.seconds)[-1]],
    )


def test_film_shows_the_first_try_and_the_carried_out_plan(
    filmed_failure: FilmedFailure,
):
    (plan,) = filmed_failure.plans
    films = filmed_failure.film()
    assert list(films) == ["first_try", plan.name]
    run = SimulatedFailure.start(circumstances=filmed_failure.find_circumstances())
    seconds = filmed_failure.stored.seconds[plan]
    assert films[plan.name].frames.shape[1] == run.model.nq
    assert len(films[plan.name].frames) == pytest.approx(
        seconds / run.seconds_per_frame, rel=0.05
    )


def test_stored_film_keeps_every_measurement_behind_the_failure(
    filmed_failure: FilmedFailure, tmp_path: Path
):
    filmed_failure.store(folder=tmp_path)
    content = json.loads((tmp_path / f"{filmed_failure.name}.json").read_text())
    measured = {
        name: round(value, 1)
        for report in content["reports"]["first_try"]
        for name, value in report["measurements"].items()
    }
    known = filmed_failure.stored.failure.known
    assert measured["cameras_apart_mm"] == known["cameras_apart"]
    assert measured["fingers_off_mm"] == known["fingers_off"]


def test_film_that_ends_differently_is_refused(filmed_failure: FilmedFailure):
    (plan,) = filmed_failure.plans
    others = {
        Outcome.SOLVED: Outcome.BROKEN,
        Outcome.BROKEN: Outcome.NOT_SOLVED,
        Outcome.NOT_SOLVED: Outcome.SOLVED,
    }
    stored = replace(
        filmed_failure.stored,
        outcomes=filmed_failure.stored.outcomes
        | {plan: others[filmed_failure.stored.outcomes[plan]]},
    )
    with pytest.raises(RedrawnEndingDiffersError):
        replace(filmed_failure, stored=stored).film()


# %% the folder of a run


@pytest.fixture
def run_folder(filmed_failure: FilmedFailure, tmp_path: Path) -> RunFolder:
    """
    :return: A run that took one decision in the stream and called a person in the last
        exam about the same failure.
    """
    stored, (plan,) = filmed_failure.stored, filmed_failure.plans
    logs, films = tmp_path / "logs", tmp_path / "films"
    films.mkdir()
    (logs / "questions").mkdir(parents=True)
    filmed_failure.store(folder=films)
    log = RunLog(path=logs / "notes_5_1.jsonl")
    log.write_start()
    log.write(
        entry=Entry.DECISION,
        number=stored.failure.number,
        plan=plan.name,
        because="a note",
        outcome=stored.outcomes[plan].name,
        raw_replies=["a reply"],
        usage={"dollars": 0.25},
    )
    log.write(entry=Entry.MEMORY, after=5, learned={"usage": {"dollars": 0.5}})
    question = {"instructions": "decide", "question": "what now", "reply": "a reply"}
    (logs / "questions" / log.path.name).write_text(json.dumps(question) + "\n")
    exam = replace(filmed_failure, stored=replace(stored, is_exam=True), plans=[])
    for ending in ("json", "npz"):
        shutil.copy(
            films / f"{filmed_failure.name}.{ending}", films / f"{exam.name}.{ending}"
        )
    log.write(
        entry=Entry.EXAM,
        number=stored.failure.number,
        after=300,
        plan=Plan.CALL_A_PERSON.name,
        because="unclear",
        outcome=Outcome.CALLED.name,
        raw_replies=["a reply"],
        usage={"dollars": 0.25},
    )
    return RunFolder(log=log.path, films=films, runs=tmp_path / "runs")


def test_run_folder_lists_every_file_with_its_hash(run_folder: RunFolder):
    run_folder.write()
    content = json.loads((run_folder.folder / "run.json").read_text())
    assert content["files"].keys() == set(SavedFile)
    for file in content["files"].values():
        saved = (run_folder.folder / file["path"]).read_bytes()
        assert sha256(saved).hexdigest() == file["sha256"]
    assert {path.name for path in run_folder.folder.iterdir()} == {
        "run.json",
        *(file.file_name for file in SavedFile),
    }


def test_run_folder_counts_deciding_and_learning_as_cost(run_folder: RunFolder):
    run_folder.write()
    content = json.loads((run_folder.folder / "run.json").read_text())
    assert (content["solution"], content["case"], content["seed"]) == (
        SolutionName.NOTES,
        "workshop_5",
        1,
    )
    assert content["cost"] == 1.0
    assert content["outcome"] == {"points_after_300": 100 * Outcome.CALLED.value}


def test_states_hold_the_first_try_and_only_the_plans_carried_out(
    run_folder: RunFolder, filmed_failure: FilmedFailure
):
    run_folder.write()
    (plan,) = filmed_failure.plans
    exam = replace(filmed_failure.stored, is_exam=True)
    exam_name = replace(filmed_failure, stored=exam).name
    with (
        np.load(run_folder.folder / SavedFile.STATES.file_name) as states,
        np.load(run_folder.films / f"{filmed_failure.name}.npz") as film,
    ):
        assert set(states) == {
            f"{filmed_failure.name}/first_try",
            f"{filmed_failure.name}/{plan.name}",
            f"{exam_name}/first_try",
        }
        assert np.array_equal(
            states[f"{filmed_failure.name}/{plan.name}"][-1],
            np.round(film[plan.name][-1], 4),
        )


# %% what a solution sees


def test_language_model_never_sees_the_truth_or_untried_outcomes():
    stored = make_failure(number=3)
    model = ScriptedModel(replies=['{"plan": "SLOW", "because": "x"}'])
    Notes(language_model=model).decide(
        episode=Episode(failure=stored.failure), is_exam=False
    )
    shown = model.questions[0].split("The failure:")[1]
    assert shown == f"\n{json.dumps(stored.failure.known)}\nTried: nothing yet"


def test_plan_of_the_other_task_is_asked_for_again():
    model = ScriptedModel(
        replies=[
            '{"plan": "PULL_HARDER", "because": "x"}',
            '{"plan": "SQUEEZE", "because": "y"}',
        ]
    )
    decision = Notes(language_model=model).decide(
        episode=Episode(failure=make_failure(number=3).failure), is_exam=False
    )
    assert decision.plan is Plan.SQUEEZE
    assert len(decision.raw_replies) == 2


# %% notes


def test_notes_apply_changes_in_order():
    notes = Notes(language_model=ScriptedModel(replies=[]), notes="red is weak")
    changed = notes.apply(
        reply={"changes": [{"find": "weak", "replace": "strong"}], "append": "blue?"}
    )
    assert (changed.notes, changed.fault) == ("red is strong\nblue?", None)


@pytest.mark.parametrize(
    "reply",
    [
        {"changes": [{"find": "red"}]},
        {"changes": ["red"]},
        {"changes": [{"find": "r", "replace": ""}, {"find": "none", "replace": ""}]},
        {"notes": "x" * 12001},
        {"other": 1},
        "no JSON",
    ],
)
def test_notes_stay_as_they_are_after_an_unusable_reply(reply: object):
    notes = Notes(language_model=ScriptedModel(replies=[]), notes="red is weak")
    assert notes.apply(reply=reply).fault is not None
    assert notes.notes == "red is weak"


# %% the run


def make_earlier_failures() -> list[Episode]:
    """
    :return: Two failures that a harder grip solved and one, met later, that it broke.
    """
    return [
        Episode(
            failure=make_failure(number=number).failure,
            trials=[Trial(plan=Plan.SQUEEZE, outcome=outcome)],
        )
        for number, outcome in enumerate(
            [Outcome.SOLVED, Outcome.SOLVED, Outcome.BROKEN]
        )
    ]


def test_look_up_counts_only_the_failures_the_condition_holds_for():
    found = EarlierFailures(episodes=make_earlier_failures()).answer(
        look_up={
            "look_up": "matching_failures",
            "condition": "case_variable.number >= 1",
        }
    )
    assert found.splitlines() == [
        "True for 2 of 3 earlier failures.",
        "- SQUEEZE: 1 times solved, 1 times broken",
        "number 2: SQUEEZE: broken",
        "number 1: SQUEEZE: solved",
    ]


@pytest.mark.parametrize(
    "condition", ["__import__('os')", "case_variable.plan == None", "number >"]
)
def test_look_up_refuses_what_is_no_condition(condition: str):
    found = EarlierFailures(episodes=make_earlier_failures()).answer(
        look_up={"look_up": "matching_failures", "condition": condition}
    )
    assert found.startswith("The condition was refused")


def test_notes_may_look_up_a_limited_number_of_times():
    look_up = json.dumps({"look_up": "failure", "number": 0})
    model = ScriptedModel(replies=[look_up, look_up, '{"notes": "red breaks"}'])
    notes = Notes(language_model=model, number_of_look_ups=1)
    earlier = make_earlier_failures()
    notes.learn(episodes=earlier)
    assert notes.notes == "red breaks"
    first, second, third = model.questions
    assert second.startswith(first)
    assert second.count(earlier[0].text) == first.count(earlier[0].text) + 1
    assert third.count(earlier[0].text) == second.count(earlier[0].text)


def test_failure_ends_when_solved_and_points_add_up():
    episode = Episode(
        failure=make_failure(number=0).failure,
        trials=[
            Trial(plan=Plan.LOOK_CLOSER, outcome=Outcome.NOT_SOLVED),
            Trial(plan=Plan.SQUEEZE, outcome=Outcome.SOLVED),
        ],
    )
    assert episode.is_over
    assert episode.points == 0.75


def test_interrupted_run_goes_on_where_it_stopped(tmp_path: Path):
    workshop = [make_failure(number=number) for number in range(10)] + [
        make_failure(number=number, is_exam=True) for number in range(4)
    ]
    plans = [Plan.LOOK_CLOSER, Plan.SQUEEZE]
    for number_of_failures in (5, 10):
        solution = ScriptedSolution(plans=plans)
        run = LongRun(
            solution=solution,
            workshop=workshop,
            log=tmp_path / "log.jsonl",
            number_of_failures=number_of_failures,
            exams=(5, 10),
        )
        run.run()
    assert solution.learned == 10
    assert sum(episode.points for episode in run.episodes) == 10 * 0.75
    entries = [
        json.loads(line) for line in (tmp_path / "log.jsonl").read_text().splitlines()
    ]
    kinds = [entry["entry"] for entry in entries]
    assert kinds.count(Entry.START) == 2
    assert kinds.count(Entry.DECISION) == 20
    assert kinds.count(Entry.MEMORY) == 2
    assert [entry["after"] for entry in entries if entry["entry"] == Entry.EXAM] == [
        5,
        5,
        5,
        5,
        10,
        10,
        10,
        10,
    ]


def test_learned_trees_find_the_plan_that_works():
    solution = LearnedTrees(seed=0)
    episodes = []
    for number in range(40):
        stored = make_failure(number=number)
        episode = Episode(failure=stored.failure)
        while not episode.is_over:
            plan = solution.decide(episode=episode, is_exam=False).plan
            episode.trials.append(Trial(plan=plan, outcome=stored.outcomes[plan]))
        episodes.append(episode)
    solution.learn(episodes=episodes)
    exam = Episode(failure=make_failure(number=41).failure)
    assert solution.decide(episode=exam, is_exam=True).plan is Plan.SQUEEZE


def test_exam_offers_one_plan_and_the_stream_three():
    model = ScriptedModel(replies=['{"plan": "SLOW", "because": "x"}'] * 2)
    episode = Episode(failure=make_failure(number=3).failure)
    for is_exam in (True, False):
        Notes(language_model=model).decide(episode=episode, is_exam=is_exam)
    stream_offer = RunPrompt.TRIES_IN_STREAM.text.format(number_of_tries=3)
    exam_offer = RunPrompt.TRIES_IN_EXAM.text
    assert [
        (exam_offer in question, stream_offer in question)
        for question in model.questions
    ] == [(True, False), (False, True)]


def test_only_the_control_is_told_the_facts():
    workshop = Workshop(seed=5)
    weak = WorkshopFacts(period=workshop.periods[-1]).name_colours(
        task=Task.DRAWER, strength=Strength.WEAK
    )
    asked = {}
    for name in (
        SolutionName.FACTS_GIVEN,
        SolutionName.NOTES,
        SolutionName.WITHOUT_MEMORY,
    ):
        model = ScriptedModel(replies=['{"plan": "SLOW", "because": "x"}'])
        name.build(language_model=model, seed=0, workshop=workshop).decide(
            episode=Episode(failure=make_failure(number=3).failure), is_exam=True
        )
        asked[name] = weak in model.questions[0]
    assert asked == {
        SolutionName.FACTS_GIVEN: True,
        SolutionName.NOTES: False,
        SolutionName.WITHOUT_MEMORY: False,
    }


def test_run_of_the_last_exam_alone_leaves_the_stream_out(tmp_path: Path):
    run = LongRun(
        solution=ScriptedSolution(plans=[Plan.SQUEEZE]),
        workshop=[make_failure(number=number) for number in range(5)]
        + [make_failure(number=number, is_exam=True) for number in (3, 203, 204)],
        log=tmp_path / "log.jsonl",
        is_only_last_exam=True,
    )
    run.run()
    entries = [
        json.loads(line) for line in (tmp_path / "log.jsonl").read_text().splitlines()
    ]
    assert sorted(
        (entry["entry"], entry["after"], entry["number"])
        for entry in entries
        if entry["entry"] != Entry.START
    ) == [(Entry.EXAM, 300, 203), (Entry.EXAM, 300, 204)]


# %% the check for room


def test_logs_of_several_workshops_and_repeats_are_brought_together(tmp_path: Path):
    for seed, repeat, plan in (
        (1, 0, Plan.SQUEEZE),
        (1, 1, Plan.SLOW),
        (2, 0, Plan.SQUEEZE),
    ):
        LongRun(
            solution=ScriptedSolution(plans=[plan]),
            workshop=[make_failure(number=203, is_exam=True)],
            log=tmp_path / f"without_memory_{seed}_{repeat}.jsonl",
            is_only_last_exam=True,
        ).run()
    found = CheckForRoom(failures=[], logs=tmp_path).read_logs()
    assert found == [
        ExamPoints(
            name=SolutionName.WITHOUT_MEMORY.value,
            after=300,
            points={
                ExamQuestion(seed=1, number=203): 0.0,
                ExamQuestion(seed=2, number=203): 1.0,
            },
        )
    ]


@pytest.mark.parametrize("share_learned", [0.5, 1.0])
def test_best_possible_finds_the_plan_that_works(share_learned: float):
    failures = []
    for number in range(40):
        stored = make_failure(number=number)
        stored.truth |= {"period": 0, "strength": Strength.STRONG.name}
        failures.append((1, stored))
    learner = InformedLearner(failures=failures, share_learned=share_learned)
    assert learner.choose() == [Plan.SQUEEZE] * 40


def test_best_possible_is_stored_like_a_run(tmp_path: Path):
    failures = [
        (1, make_failure(number=203, is_exam=True)),
        (1, make_failure(number=3)),
    ]
    check = CheckForRoom(failures=failures, logs=tmp_path)
    check.store_best_possible(chosen=[Plan.SQUEEZE, Plan.SLOW], seeds=[1], repeat=1)
    (found,) = check.read_logs()
    assert (found.name, found.after) == (SolutionName.BEST_POSSIBLE, 300)
    assert found.points == {
        ExamQuestion(seed=1, number=203): failures[0][1].outcomes[Plan.SQUEEZE].value
    }


def test_best_possible_cannot_be_run():
    with pytest.raises(CannotRunError):
        SolutionName.BEST_POSSIBLE.build(
            language_model=ScriptedModel(replies=[]), seed=0, workshop=Workshop(seed=1)
        )


def test_differences_are_taken_failure_by_failure():
    first, second = ExamQuestion(seed=1, number=1), ExamQuestion(seed=2, number=1)
    comparison = Comparison(
        better=ExamPoints(name="a", after=300, points={second: 1.0, first: 0.0}),
        other=ExamPoints(name="b", after=300, points={first: -1.0, second: 1.0}),
    )
    assert comparison.differences(seeds=[1, 2]).tolist() == [1.0, 0.0]
    assert comparison.differences(seeds=[2]).tolist() == [0.0]


def test_smallest_lead_shrinks_with_the_root_of_the_number_of_workshops():
    size = SizeOfTest(
        deviation_of_failures=0.6, deviation_of_workshops=8.0, sureness=1.0
    )
    assert size.find_smallest_lead(number_of_workshops=1) == 10.0
    assert size.find_smallest_lead(number_of_workshops=4) == 5.0
