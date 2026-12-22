"""
From what a robot observed to the sources that can explain it.

The thresholds were read off the development runs, whose seeds the pilot does not share.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from sklearn.ensemble import RandomForestClassifier

from faults import Source

# %% an answer


@dataclass(kw_only=True)
class Attribution:
    """
    What a method says a failure comes from.
    """

    candidates: list[Source]
    """
    The sources it cannot rule out, the likeliest first; empty if it has no idea.
    """

    @property
    def answer(self) -> Source | None:
        """
        :return: The one source it names, None if it says that it cannot tell.
        """
        return self.candidates[0] if len(self.candidates) == 1 else None


# %% a rule on the observed effects


@dataclass(kw_only=True)
class EffectRule:
    """
    Names sources by thresholds on what the robot observed.
    """

    can_width: float = 0.05
    """
    How wide the can is, in metres.
    """

    largest_usual_lag: float = 0.033
    """
    The largest lag of a healthy arm above the can, in metres.
    """

    noticeable_shift: float = 0.02
    """
    The least shift between two looks that is no noise, in metres.
    """

    empty_opening: float = 0.03
    """
    The opening below which the fingers hold nothing, in metres.
    """

    heaviest_usual_load: float = 8.0
    """
    The largest load of a usual can while moving, in newtons.
    """

    def attribute(self, *, evidence: dict[str, float]) -> Attribution:
        """
        :param evidence: The numbers of an :class:`~evidence.Evidence`.
        :return: The sources that fit them.
        """
        if evidence["plan_differs"]:
            return Attribution(candidates=[Source.PLAN])
        if evidence["lag_above_object"] > self.largest_usual_lag:
            return Attribution(candidates=[Source.CONTROL])
        if evidence["commanded_closing_width"] > self.can_width - 0.005:
            return Attribution(candidates=[Source.PARAMETER])
        if not evidence["seen_at_the_end"]:
            return Attribution(candidates=[Source.EXTERNAL])
        if evidence["shift_before_descending"] > self.noticeable_shift:
            return Attribution(candidates=[Source.EXTERNAL])
        closed = evidence["opening_after_closing"]
        if evidence["rise_with_lift"] > 0.1 and evidence["load_after_lift"] < 1.5:
            return Attribution(candidates=[Source.PERCEPTION])
        if closed > self.can_width + 0.003:
            return Attribution(candidates=[Source.CAPABILITY])
        if closed < self.can_width - 0.004:
            missed = [Source.PERCEPTION, Source.PARAMETER]
            if evidence["shift_after_grasping"] > self.noticeable_shift:
                missed += [Source.EXTERNAL, Source.OBJECT]
            return Attribution(candidates=missed)
        if evidence["opening_after_transfer"] < self.empty_opening:
            return Attribution(candidates=[Source.OBJECT])
        return Attribution(candidates=[])


# %% a classifier on the observed effects


@dataclass(kw_only=True)
class EffectClassifier:
    """
    Learns the sources from the failed development runs.
    """

    least_probability: float = 0.5
    """
    The probability below which it says that it cannot tell.
    """

    forest: RandomForestClassifier = field(
        default_factory=lambda: RandomForestClassifier(
            n_estimators=500,
            min_samples_leaf=2,
            class_weight="balanced",
            random_state=0,
        )
    )
    """
    The classifier.
    """

    def learn(self, *, results: list[dict]) -> None:
        """
        :param results: Runs with one true source each.
        """
        failed = [result for result in results if not result["succeeded"]]
        self.forest.fit(
            np.array([list(result["evidence"].values()) for result in failed]),
            [result["sources"][0] for result in failed],
        )

    def attribute(self, *, evidence: dict[str, float]) -> Attribution:
        """
        :param evidence: The numbers of an :class:`~evidence.Evidence`.
        :return: The most probable source, or the probable ones if none is probable
            enough.
        """
        [probabilities] = self.forest.predict_proba([list(evidence.values())])
        order = np.argsort(-probabilities)
        sources = [Source(self.forest.classes_[index]) for index in order]
        if probabilities[order[0]] >= self.least_probability:
            return Attribution(candidates=sources[:1])
        return Attribution(candidates=sources[:3])

    def probability_of(self, *, source: Source, evidence: dict[str, float]) -> float:
        """
        :param source: The source to look up.
        :param evidence: The numbers of an :class:`~evidence.Evidence`.
        :return: How probable the forest finds ``source``.
        """
        [probabilities] = self.forest.predict_proba([list(evidence.values())])
        return float(dict(zip(self.forest.classes_, probabilities))[source])


# %% the rule with probes


@dataclass(kw_only=True)
class ProbingRule:
    """
    Asks the effect rule, and probes only where it leaves several sources or none.
    """

    effect_rule: EffectRule = field(default_factory=EffectRule)
    """
    The rule on what was observed anyway.
    """

    noticeable_disagreement: float = 0.02
    """
    The least distance between the poses of two cameras that is no noise, in metres.
    """

    def attribute(
        self,
        *,
        evidence: dict[str, float],
        compare_cameras: dict,
        lift_test: dict | None,
    ) -> tuple[Attribution, int]:
        """
        :param evidence: The numbers of an :class:`~evidence.Evidence`.
        :param compare_cameras: The fields of a :class:`~probes.CameraComparison`.
        :param lift_test: The fields of a :class:`~probes.LiftTest` with the usual
            squeeze, None if no camera saw the can.
        :return: The sources that remain, and how many probes were used.
        """
        passive = self.effect_rule.attribute(evidence=evidence)
        if passive.answer is not None:
            return passive, 0
        if not compare_cameras["fixed_camera_sees_can"]:
            return Attribution(candidates=[Source.EXTERNAL]), 1
        if (
            not compare_cameras["wrist_camera_sees_can"]
            or compare_cameras["nearest_label"] != "Can"
            or compare_cameras["disagreement"] > self.noticeable_disagreement
        ):
            return Attribution(candidates=[Source.PERCEPTION]), 1
        if lift_test is None:
            return Attribution(candidates=passive.candidates), 2
        moved = evidence["shift_after_grasping"] > self.effect_rule.noticeable_shift
        if lift_test["opening_after_closing"] < self.effect_rule.can_width - 0.004:
            sources = [Source.PARAMETER] + ([Source.EXTERNAL] if moved else [])
            return Attribution(candidates=sources), 2
        if not lift_test["held"]:
            return Attribution(candidates=[Source.OBJECT]), 2
        if moved:
            return Attribution(candidates=[Source.EXTERNAL]), 2
        return Attribution(candidates=[]), 2
