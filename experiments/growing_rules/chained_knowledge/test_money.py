"""
Tests that nothing is asked once the money for its purpose could run out.
"""

from __future__ import annotations

import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import pytest

from chained_exceptions import LedgerMissingError, MoneySpentError
from language_model import LanguageModel, Usage
from money import (
    LedgerKey,
    MoneyLedger,
    MoneyPurpose,
    PaidLanguageModel,
    PriceList,
)

# %% a language model that only costs


@dataclass(kw_only=True)
class CostlyProgram(LanguageModel):
    """
    Says nothing for a price.
    """

    dollars_for_call: float
    """
    What each call costs.
    """

    is_silent_about_price: bool = False
    """
    Whether it fails without telling what it cost.
    """

    calls: int = 0
    """
    How often it was asked.
    """

    def run_program(
        self, *, instructions: str, question: str
    ) -> subprocess.CompletedProcess[str]:
        with self.lock:
            self.calls += 1
        if self.is_silent_about_price:
            return subprocess.CompletedProcess(args=[], returncode=1, stdout="")
        tokens = {
            "input_tokens": 1,
            "cache_creation_input_tokens": 0,
            "cache_read_input_tokens": 0,
            "output_tokens": 1,
        }
        answer = {
            "result": "nothing",
            "total_cost_usd": self.dollars_for_call,
            "duration_ms": 1,
            "usage": tokens,
        }
        return subprocess.CompletedProcess(
            args=[], returncode=0, stdout=json.dumps(answer)
        )


@dataclass(kw_only=True)
class CostlyModel(PaidLanguageModel, CostlyProgram):
    """
    The same behind the limits on money.
    """


@pytest.fixture
def ledger(tmp_path: Path) -> MoneyLedger:
    """
    :param tmp_path: An empty folder.
    :return: A ledger in which nothing is spent.
    """
    path = tmp_path / "ledger.jsonl"
    path.touch()
    return MoneyLedger(path=path, pause=0.001)


def make_model(
    *, ledger: MoneyLedger, purpose: MoneyPurpose, dollars: float, **more: bool
) -> CostlyModel:
    """
    :param ledger: The ledger.
    :param purpose: What it is asked for.
    :param dollars: What each call costs; it can never cost more.
    :param more: Other fields.
    :return: The language model.
    """
    return CostlyModel(
        name="made up",
        effort="none",
        most_dollars=1000.0,
        purpose=purpose,
        ledger=ledger,
        prices=PriceList(
            dollars_for_input=0.0, dollars_for_output=1e6, extra_input_tokens=0
        ),
        most_output_tokens=dollars,
        dollars_for_call=dollars,
        seconds_between_attempts=0.0,
        **more,
    )


def ask(*, model: LanguageModel) -> str:
    """
    :param model: A language model.
    :return: What it says.
    """
    return model.ask(instructions="", question="", usage=Usage())


# %% the limits


def test_gate_and_counted_runs_have_the_limits_of_the_plan():
    assert sum(one.most_dollars for one in MoneyPurpose.list_gate()) == 35
    assert MoneyPurpose.COUNTED.most_dollars == 100


@pytest.mark.parametrize("purpose", list(MoneyPurpose))
def test_nothing_is_asked_beyond_the_limit(ledger: MoneyLedger, purpose: MoneyPurpose):
    model = make_model(ledger=ledger, purpose=purpose, dollars=purpose.most_dollars / 4)
    for _ in range(4):
        ask(model=model)
    with pytest.raises(MoneySpentError):
        ask(model=model)
    assert model.calls == 4
    assert ledger.find_spending(purpose=purpose).spent == purpose.most_dollars


def test_limit_holds_when_many_ask_at_the_same_time(ledger: MoneyLedger):
    purpose = MoneyPurpose.NOT_IMPOSSIBLE
    model = make_model(ledger=ledger, purpose=purpose, dollars=purpose.most_dollars / 4)
    with ThreadPoolExecutor(16) as threads:
        errors = [threads.submit(ask, model=model).exception() for _ in range(16)]
    refused = [one for one in errors if isinstance(one, MoneySpentError)]
    assert (model.calls, len(refused)) == (4, 12)


def test_limit_holds_when_several_programs_ask(ledger: MoneyLedger):
    code = (
        "import sys; from pathlib import Path; from money import *;"
        "ledger = MoneyLedger(path=Path(sys.argv[1]), pause=0.001);"
        "purpose = MoneyPurpose.NOT_IMPOSSIBLE;"
        "share = purpose.most_dollars / 10;"
        "[ledger.settle(purpose=purpose, reserved=share, dollars=share,"
        " call=ledger.reserve(purpose=purpose, dollars=share)) for _ in range(20)]"
    )
    programs = [
        subprocess.Popen(
            [sys.executable, "-c", code, str(ledger.path)], stderr=subprocess.DEVNULL
        )
        for _ in range(3)
    ]
    assert all(one.wait() for one in programs)
    purpose = MoneyPurpose.NOT_IMPOSSIBLE
    share_spent = ledger.find_spending(purpose=purpose).spent / purpose.most_dollars
    assert 0.9 < share_spent + 0.05 <= 1.05


def test_purpose_stays_closed_for_cheaper_calls(ledger: MoneyLedger):
    purpose = MoneyPurpose.NOT_IMPOSSIBLE
    limit = purpose.most_dollars
    ask(model=make_model(ledger=ledger, purpose=purpose, dollars=0.75 * limit))
    with pytest.raises(MoneySpentError):
        ask(model=make_model(ledger=ledger, purpose=purpose, dollars=0.5 * limit))
    with pytest.raises(MoneySpentError):
        ask(model=make_model(ledger=ledger, purpose=purpose, dollars=0.01 * limit))


def test_money_of_one_purpose_is_not_used_for_another(ledger: MoneyLedger):
    full = MoneyPurpose.NOT_IMPOSSIBLE
    ask(model=make_model(ledger=ledger, purpose=full, dollars=full.most_dollars))
    ask(model=make_model(ledger=ledger, purpose=MoneyPurpose.DIFFICULTY, dollars=1.0))
    assert ledger.find_spending(purpose=full).spent == full.most_dollars


def test_call_without_a_price_counts_in_full(ledger: MoneyLedger):
    purpose = MoneyPurpose.NOT_IMPOSSIBLE
    ledger.longest_call = 0.0
    dollars = 0.4 * purpose.most_dollars
    model = make_model(
        ledger=ledger, purpose=purpose, dollars=dollars, is_silent_about_price=True
    )
    with pytest.raises(MoneySpentError):
        ask(model=model)
    assert model.calls == 2
    assert ledger.find_spending(purpose=purpose).spent == 2 * dollars


def test_call_that_costs_too_much_closes_the_purpose(ledger: MoneyLedger):
    purpose = MoneyPurpose.COUNTED
    model = make_model(ledger=ledger, purpose=purpose, dollars=1.0)
    model.dollars_for_call = 1.5
    ask(model=model)
    with pytest.raises(MoneySpentError):
        ask(model=model)
    assert model.calls == 1


def test_missing_ledger_stops_everything(tmp_path: Path):
    ledger = MoneyLedger(path=tmp_path / "none.jsonl")
    model = make_model(ledger=ledger, purpose=MoneyPurpose.COUNTED, dollars=1.0)
    with pytest.raises(LedgerMissingError):
        ask(model=model)
    assert model.calls == 0


def test_every_call_is_written_down_before_it_is_made(ledger: MoneyLedger):
    ask(model=make_model(ledger=ledger, purpose=MoneyPurpose.COUNTED, dollars=1.0))
    before, after = map(json.loads, ledger.path.read_text().splitlines())
    assert before[LedgerKey.RESERVED] == after[LedgerKey.DOLLARS] == 1.0
    assert before[LedgerKey.CALL] == after[LedgerKey.CALL]


def test_longer_questions_and_answers_can_cost_more():
    prices = PriceList(dollars_for_input=1.0, dollars_for_output=2.0)
    assert prices.find_most_dollars(
        characters=2000, output_tokens=500
    ) == pytest.approx((1000 + prices.extra_input_tokens + 2 * 500) / 1e6)
