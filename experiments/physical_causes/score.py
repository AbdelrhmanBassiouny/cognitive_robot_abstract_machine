"""
Scores every method and every recovery against the injected faults.

Usage: python score.py development_directory pilot_directory
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from dataclasses import dataclass, field
from enum import StrEnum
from math import comb
from pathlib import Path

from attribution import Attribution, EffectClassifier, EffectRule, ProbingRule
from faults import Source
from recovery import Recovery

# %% loading


def load(*, directory: Path) -> list[dict]:
    """
    :param directory: Where the results of a phase are.
    :return: The results in the order of their names.
    """
    return [
        json.loads(file.read_text())
        for file in sorted(directory.glob("[dfp][0-9]*.json"))
    ]


def kind_of(*, result: dict) -> str:
    """
    :param result: The results of one run.
    :return: The names of its faults.
    """
    return " + ".join(fault["kind"] for fault in result["faults"]) or "no_fault"


# %% methods


@dataclass(kw_only=True)
class Methods:
    """
    The answers of every method for one failed run.
    """

    diagnoses: dict[str, dict]
    """
    What coraplex said, by run.
    """

    readings: dict[str, dict]
    """
    What the language model said, by run.
    """

    classifier: EffectClassifier
    """
    The trained classifier.
    """

    rule: ProbingRule = field(default_factory=ProbingRule)
    """
    The rule with probes, which holds the effect rule.
    """

    @staticmethod
    def attribution_of_diagnosis(*, diagnosis: dict) -> Attribution:
        """
        :param diagnosis: What coraplex said.
        :return: The sources its text tells the reader to check.
        """
        if not diagnosis["noticed"]:
            return Attribution(candidates=[])
        if diagnosis["never_held"]:
            return Attribution(candidates=[Source.PERCEPTION, Source.PARAMETER])
        return Attribution(candidates=[Source.OBJECT, Source.CAPABILITY])

    def answer(self, *, result: dict) -> dict[str, Attribution]:
        """
        :param result: The results of a run.
        :return: The answer of every method.
        """
        evidence = result["evidence"]
        answers = {
            "a_failure_diagnosis": self.attribution_of_diagnosis(
                diagnosis=self.diagnoses[result["identifier"]]
            ),
            "b1_effect_rule": self.rule.effect_rule.attribute(evidence=evidence),
            "b2_classifier": self.classifier.attribute(evidence=evidence),
        }
        if self.readings:
            answers["c_language_model"] = Attribution(
                candidates=[
                    Source(candidate)
                    for candidate in self.readings[result["identifier"]]["candidates"]
                ]
            )
        if result["succeeded"]:
            answers["d_rule_with_probes"] = answers["b1_effect_rule"]
            return answers
        answers["d_rule_with_probes"] = self.rule.attribute(
            evidence=evidence,
            compare_cameras=result["compare_cameras"],
            lift_test=result["lift_test_10"],
        )[0]
        answers["d_as_performed"] = Attribution(
            candidates=result["probe_then_recover"]["candidates"]
        )
        return answers


def verdict_of(*, attribution: Attribution, sources: list[str]) -> str:
    """
    :param attribution: An answer.
    :param sources: The true sources.
    :return: How the answer counts.
    """
    if attribution.answer is not None:
        return "right" if attribution.answer in sources else "wrong"
    if not attribution.candidates:
        return "no idea"
    if set(sources) & set(attribution.candidates):
        return "cannot tell, honest"
    return "cannot tell, true source left out"


class Actor(StrEnum):
    """
    Who caused an unexpected effect.
    """

    ROBOT = "robot itself"
    """
    Its perception, abilities, control, settings or plan.
    """

    ANOTHER_ACTOR = "another actor"
    """
    Somebody else.
    """

    ENVIRONMENT = "environment or object"
    """
    What the object is like.
    """

    NOBODY = "nobody"
    """
    Nothing unexpected happened.
    """

    @classmethod
    def from_source(cls, *, source: Source) -> Actor:
        """
        :return: Who is behind ``source``.
        """
        return {
            Source.EXTERNAL: cls.ANOTHER_ACTOR,
            Source.OBJECT: cls.ENVIRONMENT,
            Source.NONE: cls.NOBODY,
        }.get(source, cls.ROBOT)

    @classmethod
    def describe_answer(cls, *, attribution: Attribution, succeeded: bool) -> str:
        """
        :return: The one actor all candidates share, or that the method cannot tell.
        """
        if not attribution.candidates:
            return cls.NOBODY if succeeded else "cannot tell"
        actors = {cls.from_source(source=source) for source in attribution.candidates}
        return actors.pop() if len(actors) == 1 else "cannot tell"


def sign_test(*, wins: int, losses: int) -> float:
    """
    :return: The two-sided probability of a split at least this uneven by chance.
    """
    total = wins + losses
    tail = sum(comb(total, count) for count in range(max(wins, losses), total + 1))
    return min(1.0, 2 * tail / 2**total)


# %% the report


def report_actors(*, runs: list[dict], methods: Methods) -> None:
    """
    Prints, for every method, who really caused the effect against who it says did.
    """
    counts: dict[str, dict[str, Counter]] = {}
    for result in runs:
        actors = {
            Actor.from_source(source=Source(source)) for source in result["sources"]
        } or {Actor.NOBODY}
        true = " + ".join(sorted(actors))
        true += ", went well" if result["succeeded"] else ", failed"
        for name, answer in methods.answer(result=result).items():
            said = Actor.describe_answer(
                attribution=answer, succeeded=result["succeeded"]
            )
            counts.setdefault(name, {}).setdefault(true, Counter())[str(said)] += 1
    for name, by_actor in counts.items():
        print(f"\n## {name}")
        for true, said in sorted(by_actor.items()):
            print(f"  {true:45s} {dict(said)}")


def report_confidence(
    *, failed: list[dict], development: list[dict], methods: Methods
) -> None:
    """
    Prints how sure every method was of its single answers, and how often it was right.
    """
    given: dict[tuple[str, Source], list[bool]] = {}
    for result in development:
        if result["succeeded"]:
            continue
        evidence = result["evidence"]
        for name, answer in (
            ("b1_effect_rule", methods.rule.effect_rule.attribute(evidence=evidence)),
            (
                "d_rule_with_probes",
                methods.rule.attribute(
                    evidence=evidence,
                    compare_cameras=result["compare_cameras"],
                    lift_test=result["lift_test_10"],
                )[0],
            ),
        ):
            given.setdefault((name, answer.answer), []).append(
                answer.answer in result["sources"]
            )
    stated: dict[str, list[tuple[float, bool]]] = {}
    for result in failed:
        answers = methods.answer(result=result)
        for name in ("b1_effect_rule", "d_rule_with_probes"):
            source = answers[name].answer
            if source is not None:
                right = given.get((name, source), [])
                stated.setdefault(name, []).append(
                    ((sum(right) + 1) / (len(right) + 2), source in result["sources"])
                )
        classified = answers["b2_classifier"].candidates[0]
        stated.setdefault("b2_classifier, always asked", []).append(
            (
                methods.classifier.probability_of(
                    source=classified, evidence=result["evidence"]
                ),
                classified in result["sources"],
            )
        )
        if methods.readings:
            reading = methods.readings[result["identifier"]]
            stated.setdefault("c_language_model, first source", []).append(
                (reading["confidence"], reading["candidates"][0] in result["sources"])
            )
    for name, pairs in stated.items():
        print(f"\n## {name}: {len(pairs)} answers")
        for low, high in ((0, 0.5), (0.5, 0.7), (0.7, 0.85), (0.85, 1.01)):
            inside = [pair for pair in pairs if low <= pair[0] < high]
            if inside:
                print(
                    f"  stated {low:.2f} to {min(high, 1):.2f}: mean"
                    f" {sum(pair[0] for pair in inside) / len(inside):.2f}, right"
                    f" {sum(pair[1] for pair in inside)}/{len(inside)}"
                )


def report_citations(*, runs: list[dict], methods: Methods, traces: Path) -> None:
    """
    Prints how many of the observations the language model cites are in the trace.
    """
    cited, missing = 0, []
    for result in runs:
        outcome = "is" if result["succeeded"] else "is not"
        told = f"A person says: the can {outcome} properly in its compartment. "
        text = (traces / f"{result['identifier']}.txt").read_text()
        trace = told + " ".join(text.split())
        for citation in methods.readings[result["identifier"]]["cited"]:
            cited += 1
            if " ".join(citation.split()) not in trace:
                missing.append((result["identifier"], citation))
    print(f"{cited - len(missing)} of {cited} cited observations are in the trace")
    for identifier, citation in missing:
        print(f"  not found, {identifier}: {citation}")


def report_attribution(*, failed: list[dict], methods: Methods) -> dict[str, dict]:
    """
    Prints the counts of every method over ``failed``.

    :return: The verdict of every method for every run.
    """
    verdicts: dict[str, dict] = {}
    for result in failed:
        for name, answer in methods.answer(result=result).items():
            verdicts.setdefault(name, {})[result["identifier"]] = verdict_of(
                attribution=answer, sources=result["sources"]
            )
    for name, by_run in verdicts.items():
        print(f"{name:22s} {dict(Counter(by_run.values()))} of {len(by_run)}")
    return verdicts


def report_confusions(*, failed: list[dict], methods: Methods) -> None:
    """
    Prints, for every method, the true kinds against the answers.
    """
    counts: dict[str, dict[str, Counter]] = {}
    for result in failed:
        for name, answer in methods.answer(result=result).items():
            said = answer.answer or "/".join(answer.candidates) or "no idea"
            counts.setdefault(name, {}).setdefault(kind_of(result=result), Counter())[
                str(said)
            ] += 1
    for name, by_kind in counts.items():
        print(f"\n## {name}")
        for kind, said in sorted(by_kind.items()):
            print(f"  {kind:42s} {dict(said)}")


def report_recoveries(*, failed: list[dict], methods: Methods) -> None:
    """
    Prints how often every recovery and every attributed recovery solved the task, and
    in how much robot time.
    """
    solvable = [
        result
        for result in failed
        if any(outcome["succeeded"] for outcome in result["recoveries"].values())
    ]
    print(f"\nsolvable {len(solvable)} of {len(failed)} failed runs")
    solved: dict[str, dict[str, bool]] = {}
    seconds: dict[str, list[float]] = {}

    def add(name: str, result: dict, outcome: dict | None) -> None:
        solved.setdefault(name, {})[result["identifier"]] = bool(
            outcome and outcome["succeeded"]
        )
        seconds.setdefault(name, []).append(
            outcome["simulated_seconds"] if outcome else 0.0
        )

    for result in solvable:
        for recovery in Recovery:
            add(recovery, result, result["recoveries"][recovery])
        named = {
            name: answer.answer
            for name, answer in methods.answer(result=result).items()
        }
        named["true_source"] = Source(result["sources"][0])
        for name, source in named.items():
            suited = Recovery.suited_to(source=source or Source.NONE)
            add(
                f"suited to {name}",
                result,
                result["recoveries"][suited] if suited else None,
            )
        add("PROBE THEN RECOVER", result, result["probe_then_recover"])
    for name, by_run in solved.items():
        print(
            f"{name:32s} {sum(by_run.values()):3d}/{len(by_run)}"
            f"  mean robot time {sum(seconds[name]) / len(by_run):5.1f} s"
        )
    own = solved["PROBE THEN RECOVER"]
    for other in (Recovery.RETRY_THREE_TIMES, Recovery.CAREFUL, Recovery.EVERYTHING):
        wins = sum(own[run] and not solved[other][run] for run in own)
        losses = sum(solved[other][run] and not own[run] for run in own)
        print(
            f"probe then recover against {other}: only it {wins}, only the other"
            f" {losses}, sign test p = {sign_test(wins=wins, losses=losses):.3f}"
        )
    print("\nby kind, over all failed runs:")
    by_kind: dict[str, dict[str, Counter]] = {}
    for result in failed:
        outcomes = {**result["recoveries"], "probe": result["probe_then_recover"]}
        row = by_kind.setdefault(kind_of(result=result), {})
        for name, outcome in outcomes.items():
            row.setdefault(name, Counter())[outcome["succeeded"]] += 1
    for kind, row in sorted(by_kind.items()):
        cells = [f"{name} {count[True]}/{count.total()}" for name, count in row.items()]
        print(f"  {kind}: {', '.join(cells)}")


if __name__ == "__main__":
    development, pilot = (load(directory=Path(argument)) for argument in sys.argv[1:3])
    classifier = EffectClassifier()
    classifier.learn(results=development)
    directory = Path(sys.argv[2])
    readings = directory / "language_model.json"
    methods = Methods(
        diagnoses=json.loads((directory / "failure_diagnosis.json").read_text()),
        readings=json.loads(readings.read_text()) if readings.exists() else {},
        classifier=classifier,
    )
    print("runs and successes by kind:")
    outcomes = Counter((kind_of(result=run), run["succeeded"]) for run in pilot)
    for kind in sorted({kind for kind, _ in outcomes}):
        print(
            f"  {kind:42s} succeeded {outcomes[kind, True]}, failed {outcomes[kind, False]}"
        )
    failed = [result for result in pilot if not result["succeeded"]]
    single = [result for result in failed if len(result["faults"]) == 1]
    pairs = [result for result in failed if len(result["faults"]) == 2]
    print("\n# failed runs with one fault")
    report_attribution(failed=single, methods=methods)
    print("\n# failed runs with two faults")
    report_attribution(failed=pairs, methods=methods)
    report_confusions(failed=failed, methods=methods)
    print("\n# who caused the unexpected effect, all runs")
    report_actors(runs=pilot, methods=methods)
    print("\n# confidence, failed runs with one fault")
    report_confidence(failed=single, development=development, methods=methods)
    if methods.readings:
        print("\n# citations")
        report_citations(runs=pilot, methods=methods, traces=directory / "traces")
    print("\n# recoveries, one fault")
    report_recoveries(failed=single, methods=methods)
    print("\n# recoveries, two faults")
    report_recoveries(failed=pairs, methods=methods)
