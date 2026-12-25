"""
Asks one version of the rule engine everything again that the finished experiments and
the chained test rest on, and compares each answer with plain Python.

No language model is asked and no result file of an experiment is changed.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Callable, Iterator
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass
from functools import partial
from pathlib import Path

from chained_lots import KnowledgeSize
from chained_rules import ChainedRules
from comparing import Comparison
from entries import Lot
from krrood.entity_query_language.rdr.single_class import EQLSingleClassRDR
from language_model import LanguageModel
from plain_rules import SavedRulesFile
from practice_cases import PracticeCase
from practice_questions import PracticeQuestion
from question_step import QuestionStep
from saved import SavedKnowledge
from saved_answers import SavedAnswersComparison
from saved_rules import SavedRulesComparison
from written_rules import GrowingRules, TrustRules

# %% the parts


def recheck_question(*, question: PracticeQuestion) -> list[Comparison]:
    """
    :param question: A rule question.
    :return: Its rules and every answer to it.
    """
    cases = PracticeCase.load_all()
    rules = SavedRulesComparison(cases=cases)
    file = SavedRulesFile(path=question.rules_path)
    engine = EQLSingleClassRDR.load(path=str(file.path))
    rules.compare(engine=engine, plain=file.rules, name=question.identifier)
    rules.count_rows(engine=engine, plain=file.rules, name=question.identifier)
    nobody = LanguageModel(name="nobody", effort="low", most_dollars=0.0)
    answers = SavedAnswersComparison(
        question=question,
        cases=cases,
        step=QuestionStep(language_model=nobody, krrood_source=Path(), path=Path()),
    )
    return rules.all + answers.compare_all()


def recheck_trust_run(*, folder: Path) -> list[Comparison]:
    """
    :param folder: A run of the trust test with rules.
    :return: Its rules and everything that was decided with them.
    """
    _, case, repeat = folder.name.split("__")
    test = folder.parent.parent
    lot = Lot.from_json(data=json.loads((test / "lots" / f"{case}.json").read_text()))
    alone = Comparison(about="trust test: new entries, each by itself")
    whole = Comparison(about="trust test: the saved knowledge")
    decided = Comparison(about="trust test: plans chosen during the runs")
    faithful = Comparison(about="trust test: rules found to differ from their words")
    rules = TrustRules(
        folder=folder,
        saved_path=test
        / "written_forms"
        / f"rules_workshop_{lot.workshop}_{repeat}.json",
        lot=lot,
        knowledge=SavedKnowledge.load(workshop=lot.workshop, after=lot.after),
    )
    rules.compare_engine(alone=alone, whole=whole)
    rules.compare_run(decided=decided)
    rules.compare_faithful(faithful=faithful)
    return [alone, whole, decided, faithful]


def recheck_growing_run(
    *, folder: Path, number_of_others: int = 40
) -> list[Comparison]:
    """
    :param folder: A run with growing knowledge as rules.
    :param number_of_others: How many failures nobody asked about are tried as well.
    :return: Its rules and the entries it named for each question.
    """
    rules = GrowingRules(folder=folder, lot_number=int(folder.name.split("_")[3]))
    alone = Comparison(about="growing knowledge: entries, each by itself")
    decided = Comparison(about="growing knowledge: entries named during the runs")
    stored = SavedKnowledge.load(workshop=1, after=300).stored[:number_of_others]
    rules.compare_engine(alone=alone, others=[one.failure for one in stored])
    rules.compare_run(decided=decided)
    return [alone, decided]


# %% all of it


@dataclass(kw_only=True)
class Recheck:
    """
    Everything that is asked again.
    """

    experiments: Path = Path(__file__).parent.parent
    """
    The folder with the experiments.
    """

    chained_lots: tuple[int, ...] = (101, 102, 1, 2, 3)
    """
    The lots of the chained test.
    """

    workers: int = 4
    """
    How many parts run at the same time.
    """

    def list_parts(self) -> Iterator[Callable[[], list[Comparison]]]:
        """
        :return: The parts, the longest first.
        """
        growing = (self.experiments / "growing_knowledge" / "runs").glob("rules__*")
        for folder in sorted(
            growing, key=lambda one: self.read_size(folder=one), reverse=True
        ):
            yield partial(recheck_growing_run, folder=folder)
        for size in sorted(KnowledgeSize, reverse=True):
            for number in self.chained_lots:
                yield ChainedRules(lot_number=number, size=size).compare_all
        for folder in sorted((self.experiments / "trust_test/runs").glob("rules__*")):
            yield partial(recheck_trust_run, folder=folder)
        for question in PracticeQuestion.load_all():
            yield partial(recheck_question, question=question)

    @staticmethod
    def read_size(*, folder: Path) -> int:
        """
        :param folder: A run with growing knowledge.
        :return: How many entries it had.
        """
        return int(folder.name.split("_")[5])

    def compare_all(self) -> list[Comparison]:
        """
        :return: Every comparison, the parts about the same joined.
        """
        joined: dict[str, Comparison] = {}
        with ProcessPoolExecutor(max_workers=self.workers) as pool:
            for running in [pool.submit(part) for part in self.list_parts()]:
                for one in running.result():
                    if one.about in joined:
                        joined[one.about].join(other=one)
                    else:
                        joined[one.about] = one
        return list(joined.values())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine", help="which version of the engine runs")
    parser.add_argument("path", type=Path, help="the file for the result")
    arguments = parser.parse_args()
    found = Recheck().compare_all()
    for one in found:
        print(f"{one.different:6} of {one.asked:6} differ: {one.about}", flush=True)
    content = {
        "engine": arguments.engine,
        "comparisons": [asdict(one) for one in found],
    }
    arguments.path.write_text(json.dumps(content, indent=1) + "\n")
