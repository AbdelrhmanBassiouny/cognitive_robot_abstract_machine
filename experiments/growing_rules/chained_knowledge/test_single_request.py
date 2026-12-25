"""
Tests that each call asks the language model once, however its reply ends.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from typing_extensions import Any

from asking import AskingStep, Interviewer, Task
from chained_exceptions import NoReplyError
from chained_lots import ChainedLot
from chained_runs import RunFolders
from chained_settings import SettingsToTry
from count import SolutionName
from gate_model import GateBook, SettingsSearch
from language_model import LanguageModel, Usage
from made_up_model import MadeUpModelMaker
from made_up_service import MadeUpService
from money import MoneyPurpose
from single_request import ReplyEnd, SingleRequestProgram, WrittenEvents
from test_money import CostlyModel, ask, make_model

# %% the real program with a made up service


@pytest.fixture
def clean_environment(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """
    Leave nothing in the environment with which the program could reach a service that
    costs money.

    :param tmp_path: An empty folder.
    :param monkeypatch: Undoes everything afterwards.
    """
    for name in set(os.environ) - {"PATH"}:
        monkeypatch.delenv(name)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "made up")


def call(
    *, program: type[LanguageModel], service: MadeUpService, patch: pytest.MonkeyPatch
) -> subprocess.CompletedProcess[str]:
    """
    :param program: How the command line program is called.
    :param service: Who answers.
    :param patch: Tells the program where the service is.
    :return: What the program wrote about one call.
    """
    model = program(
        name="made-up", effort="medium", most_dollars=1.0, most_output_tokens=32000
    )
    with service.serve() as address:
        patch.setenv("ANTHROPIC_BASE_URL", address)
        return model.run_program(instructions="Be short.", question="Say something.")


needs_program = pytest.mark.skipif(
    shutil.which("claude") is None, reason="the command line program is not installed"
)


@needs_program
@pytest.mark.parametrize(
    "end, reply", [(ReplyEnd.FINISHED, "made up"), (ReplyEnd.TOO_LONG, "")]
)
def test_one_call_makes_one_request(
    clean_environment: None,
    monkeypatch: pytest.MonkeyPatch,
    end: ReplyEnd,
    reply: str,
):
    service = MadeUpService(end=end)
    done = call(program=SingleRequestProgram, service=service, patch=monkeypatch)
    answer = json.loads(done.stdout)
    assert (done.returncode, len(service.requests)) == (0, 1)
    assert answer["result"] == reply
    assert answer["usage"]["output_tokens"] == service.requests[0]["max_tokens"]
    assert answer["usage"]["input_tokens"] == 1000
    assert answer["total_cost_usd"] > 0


def list_what_the_model_reads(*, request: dict[str, Any]) -> str:
    """
    :param request: What was asked.
    :return: Everything that reaches the language model or steers it; left out are the
        name of the empty folder, who asked, and how thoughts are shown.
    """
    kept = {name: value for name, value in request.items() if name != "metadata"}
    kept["thinking"] = kept["thinking"]["type"]
    return re.sub(r"directory: \S+", "directory", json.dumps(kept, sort_keys=True))


@needs_program
def test_model_is_not_told_that_its_replies_are_limited(
    clean_environment: None, monkeypatch: pytest.MonkeyPatch
):
    read = []
    for program in (LanguageModel, SingleRequestProgram):
        service = MadeUpService(end=ReplyEnd.FINISHED)
        call(program=program, service=service, patch=monkeypatch)
        read.append(list_what_the_model_reads(request=service.requests[0]))
    assert read[0] == read[1]


@needs_program
def test_program_by_itself_asks_again_when_a_reply_is_too_long(
    clean_environment: None, monkeypatch: pytest.MonkeyPatch
):
    service = MadeUpService(end=ReplyEnd.TOO_LONG)
    done = call(program=LanguageModel, service=service, patch=monkeypatch)
    assert done.returncode != 0
    assert len(service.requests) == 4


# %% what the program wrote


def test_program_that_ended_early_has_not_answered():
    assert not WrittenEvents.from_lines(text="").is_answered
    failed = {"type": "result", "terminal_reason": "api_error", "stop_reason": None}
    assert not WrittenEvents(events=[failed]).is_answered


# %% how long a reply may be


def test_only_who_needs_longer_replies_gets_them(
    models: MadeUpModelMaker, folders: RunFolders, practice_lot: ChainedLot
):
    longer = 2 * models.most_output_tokens
    models.longest_replies = {SolutionName.MODEL_ALONE: longer}
    for solution in (SolutionName.MODEL_ALONE, SolutionName.NOTES):
        SettingsSearch(
            solution=solution,
            models=models,
            book=GateBook(folders=folders),
            lot=practice_lot,
            to_try=SettingsToTry(changes={solution: [{}]}),
        ).search()
    lengths = [one.most_output_tokens for one in models.made]
    assert lengths == [longer, models.most_output_tokens]


# %% a reply that says nothing


class SilentModel(CostlyModel):
    """
    Costs something and says nothing.
    """

    def run_program(
        self, *, instructions: str, question: str
    ) -> subprocess.CompletedProcess[str]:
        done = super().run_program(instructions=instructions, question=question)
        answer = json.loads(done.stdout) | {"result": ""}
        return subprocess.CompletedProcess(
            args=[], returncode=0, stdout=json.dumps(answer)
        )


@pytest.fixture
def silent_model(models: MadeUpModelMaker) -> SilentModel:
    """
    :param models: Knows a ledger in which nothing is spent.
    :return: A language model that says nothing.
    """
    costly = make_model(ledger=models.ledger, purpose=MoneyPurpose.COUNTED, dollars=1.0)
    return SilentModel(**vars(costly) | {"calls": 0})


def test_silence_is_paid_for_and_reported(silent_model: SilentModel):
    with pytest.raises(NoReplyError):
        ask(model=silent_model)
    assert silent_model.usage.dollars == 1.0


def test_silence_ends_the_interview_without_an_answer(silent_model: SilentModel):
    interviewer = Interviewer(language_model=silent_model)
    task = Task(instructions="", question="", find_fault=lambda reply: None)
    [held] = interviewer.hold_all(step=AskingStep.FAULTS, tasks=[task])
    assert held.reply is None
    assert held.interview.usage.dollars == 1.0
    assert (silent_model.calls, interviewer.count_without_answer()) == (1, 1)
