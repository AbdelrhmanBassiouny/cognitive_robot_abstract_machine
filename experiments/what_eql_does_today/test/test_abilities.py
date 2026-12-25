"""
The table of abilities says what the recorded runs say.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from typing_extensions import Any

from run_all import Outcome, ProgramRunner
from workshop import make_workshop

HERE = Path(__file__).resolve().parent.parent

# %% what was recorded


@pytest.fixture(scope="module")
def table() -> dict[str, Any]:
    """
    :return: The table of abilities.
    """
    return json.loads((HERE / "abilities.json").read_text())


@pytest.fixture(scope="module")
def outcomes() -> dict[str, str]:
    """
    :return: How each program ended, on main, or with the unmerged engine for learned
        rules in EQL.
    """
    recorded = json.loads((HERE / "results" / "main.json").read_text())
    recorded += json.loads((HERE / "results" / "learned_rules_in_eql.json").read_text())
    return {one["program"]: one["outcome"] for one in recorded}


# %% the table against them


def test_every_program_was_run(outcomes):
    assert set(ProgramRunner(sources="").programs()) == set(outcomes)


def test_programs_that_show_an_ability_end_as_expected(table, outcomes):
    shown = {name for one in table["abilities"] for name in one["programs"]}
    assert {outcomes[name] for name in shown} == {Outcome.AS_EXPECTED}


def test_programs_that_show_something_wrong_end_differently(table, outcomes):
    wrong = [one for one in table["limits"] if one["kind"] == "silently wrong"]
    assert {outcomes[one["program"]] for one in wrong} == {Outcome.DIFFERENT}


def test_every_limit_is_used_and_explained(table):
    used = {name for one in table["abilities"] for name in one["limits"]}
    assert used == {one["id"] for one in table["limits"]}


def test_repaired_limits_end_as_expected_on_their_branch(table):
    branches = json.loads((HERE / "results" / "branches.json").read_text())
    repaired = {
        (f"#{branch['pull_request']}", one["program"])
        for branch in branches
        for one in branch["ends_differently"]
        if one["here"] == Outcome.AS_EXPECTED
    }
    claimed = {
        (one["repaired_by"], one["program"])
        for one in table["limits"]
        if one["repaired_by"]
    }
    assert claimed <= repaired


def test_programs_that_fail_are_all_in_the_table(table, outcomes):
    failing = {
        name
        for name, outcome in outcomes.items()
        if outcome != Outcome.AS_EXPECTED and not name.startswith("without_eql")
    }
    named = {
        name
        for one in table["limits"]
        for name in (one["program"], *one["also_shown_by"])
    }
    should_stop = {"learned_in_eql.a_condition_that_calls_something_is_refused"}
    assert failing - named == should_stop


# %% the small world


def test_every_part_was_made_by_a_machine_of_the_workshop():
    machines, parts = make_workshop(parts=30)
    assert {part.made_by for part in parts} == set(machines)
