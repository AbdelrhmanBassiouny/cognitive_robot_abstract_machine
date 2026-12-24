"""
Checks that the workshop, the log and the solutions of the long run do what the protocol
says.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import pytest

from cases import Task
from failures import Colour, Ending, Failure, ObjectKind, Outcome, Plan
from language_model import LanguageModel, Usage
from long_run import Entry, LongRun
from solutions import Decision, Episode, LearnedTrees, Notes, Solution, Trial
from stored_workshop import StoredFailure
from workshop import Strength, Workshop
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
