"""
Tests that everybody is told the same, whatever the solution.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from chained_lots import ChainedLot
from chained_prompts import ChainedPrompt, describe_background, describe_meaning
from chained_runs import ChainedRun
from gate_model import SmallGroupDrawer, SmallGroupsCheck
from made_up_model import MadeUpModelMaker
from money import MoneyPurpose

# %% what a person has read


@pytest.fixture(scope="module")
def introduction() -> str:
    """
    :return: What a person was given to judge the examples.
    """
    return (Path(__file__).parent / "examples_introduction.md").read_text()


@pytest.fixture(scope="module")
def disputed_rules(introduction: str) -> list[str]:
    """
    :param introduction: What a person was given.
    :return: The rules in it that are open to dispute, word for word.
    """
    rules = [line for line in introduction.splitlines() if line.startswith("- ")]
    return [text for line in rules for text in re.findall(r"\*\*(.+?)\*\*", line)]


@pytest.fixture
def asked(finished_run: ChainedRun) -> list[tuple[str, str]]:
    """
    :param finished_run: A whole run of each solution.
    :return: The instructions and the question of everything that was asked in it.
    """
    return finished_run.maker.language_model.asked


# %% the same for everybody


def test_two_rules_are_open_to_dispute(disputed_rules: list[str]):
    assert len(disputed_rules) == 2


def test_disputed_rules_stand_in_every_prompt_of_every_solution(
    asked: list[tuple[str, str]], disputed_rules: list[str]
):
    assert asked
    for instructions, _ in asked:
        for rule in disputed_rules:
            assert rule in instructions


def test_background_and_meaning_stand_in_every_prompt_of_every_solution(
    asked: list[tuple[str, str]],
):
    for instructions, _ in asked:
        assert describe_background() in instructions
        assert describe_meaning() in instructions


def test_disputed_rules_stand_in_the_prompt_of_step_3(
    models: MadeUpModelMaker, practice_lot: ChainedLot, disputed_rules: list[str]
):
    model = models.make(purpose=MoneyPurpose.NOT_IMPOSSIBLE)
    check = SmallGroupsCheck(language_model=model, lots=[practice_lot])
    groups = SmallGroupDrawer(lot=practice_lot).draw()
    [task, *_] = check.make_tasks(groups=groups)
    for rule in disputed_rules:
        assert rule in task.instructions


def test_nothing_is_left_to_fill_in(asked: list[tuple[str, str]]):
    places = [
        name
        for prompt in ChainedPrompt
        for name in re.findall(r"(?<!\{)\{(\w+)\}(?!\})", prompt.text)
    ]
    for instructions, _ in asked:
        assert not [name for name in places if f"{{{name}}}" in instructions]
        assert "{{" not in instructions


def test_everyday_words_are_those_a_person_has_read(introduction: str):
    assert ChainedPrompt.EVERYDAY_WORDS.text in introduction
