"""
Looks again at the answers that step 2 of the gate saved, without asking a language
model.
"""

from __future__ import annotations

import gzip
import json
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path

from typing_extensions import Any

from chained_lots import ChainedLot, KnowledgeSize
from chained_runs import RunFolders, SolutionMaker
from chained_scoring import AlarmJudge, JudgedAlarm, JudgedFault
from chained_settings import SettingsToTry
from count import SolutionName
from entry_languages import RulesLanguage
from made_up_model import MadeUpProgram, RightAnswers
from recording import DecisionRecorder
from replies import AlarmReader, ReplyKey
from written_solution import WrittenKnowledge

# %% what the notes found before their money was gone


@dataclass(kw_only=True, frozen=True)
class ReadPages:
    """
    What the finished pages of the notes have shown.
    """

    finished: frozenset[str]
    """
    The pages whose reader gave an answer.
    """

    unfinished: frozenset[str]
    """
    The pages whose reader was still looking things up.
    """

    alarms: list[JudgedAlarm]
    """
    Every alarm with its verdict.
    """

    faults: list[JudgedFault]
    """
    Every planted fault with the alarm that found it.
    """


@dataclass(kw_only=True)
class SavedAnswers:
    """
    The answers of step 2 about the smaller practice knowledge.
    """

    lot: ChainedLot = field(default_factory=lambda: ChainedLot.load(lot_number=101))
    """
    The practice lot that was used.
    """

    folders: RunFolders = field(default_factory=RunFolders)
    """
    Where the answers are.
    """

    @cached_property
    def judge(self) -> AlarmJudge:
        """
        Knows what is really wrong.
        """
        return DecisionRecorder(lot=self.lot, size=KnowledgeSize.SMALL).judge

    def load(self, *, solution: SolutionName, number: int) -> list[dict[str, str]]:
        """
        :param solution: A solution.
        :param number: Which of its tries, counted from 1.
        :return: Every question with its reply.
        """
        path: Path = (
            self.folders.gate / "asked" / f"settings_{solution}_{number}.jsonl.gz"
        )
        return [
            json.loads(line)
            for line in gzip.decompress(path.read_bytes()).decode().splitlines()
        ]

    def judge_pages(self) -> ReadPages:
        """
        :return: What the first try of the notes found, page by page.
        """
        entries = self.lot.take(size=KnowledgeSize.SMALL)
        reader = AlarmReader(known={entry.number for entry in entries})
        pages: set[str] = set()
        answers: dict[str, dict[str, Any]] = {}
        for asked in self.load(solution=SolutionName.NOTES, number=1):
            if asked["question"].startswith("entry_"):
                continue
            page = asked["question"].partition(":")[0]
            pages.add(page)
            reply = json.loads(asked["reply"])
            if ReplyKey.FAULTS in reply:
                answers[page] = reply
        alarms = [
            one.alarm for reply in answers.values() for one in reader.read(reply=reply)
        ]
        judged = self.judge.judge_alarms(alarms=alarms)
        return ReadPages(
            finished=frozenset(answers),
            unfinished=frozenset(pages - answers.keys()),
            alarms=judged,
            faults=self.judge.judge_faults(judged=judged),
        )

    # %% what was written down as Python and as rules

    def read_written(self, *, solution: SolutionName, number: int) -> WrittenKnowledge:
        """
        :param solution: Python or rules.
        :param number: Which of its tries, counted from 1.
        :return: The solution with everything that was written in this try.
        """
        nobody = MadeUpProgram(
            name="nobody",
            effort="none",
            most_dollars=0.0,
            answers=RightAnswers(lot=self.lot),
            dollars_for_call=0.0,
        )
        written = SolutionMaker(lot=self.lot, language_model=nobody).make(
            name=solution,
            size=KnowledgeSize.SMALL,
            settings=SettingsToTry.make_first(solution=solution),
        )
        for asked in self.load(solution=solution, number=number):
            written.texts |= written.language.split(text=asked["reply"])
        return written


# %% how long the rule trees get


def count_longest_tree(*, lot: ChainedLot, size: KnowledgeSize) -> int:
    """
    :param lot: A lot.
    :param size: How many of its entries are used.
    :return: How many rules the longest tree at any station has, when a program writes the
        entries down.
    """
    language = RulesLanguage()
    statements = {entry.number: entry.said for entry in lot.take(size=size)}
    decider = language.make_decider(text=language.writer.write(statements=statements))
    return max(
        len(tree.rules)
        for station in decider.checker.knowledge
        for tree in decider.grow_trees(station=station)
    )
