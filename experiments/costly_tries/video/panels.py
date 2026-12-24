"""
Turns counted runs of costly tries into what the viewer sees: the robot, what it does, the saved
rule or test behind it, its sensors and how it ended.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import cached_property
from hashlib import sha256
from pathlib import Path

import numpy as np
from actions import Action, Probe, Repair, Report, Symptom
from cases import Source, Task
from experiment_videos.exceptions import ReplayDiffers
from experiment_videos.film import (
    CloseFilm,
    PanelNote,
    PictureSource,
    RunEnding,
    RunPanel,
    SensorDisplay,
    SideBySideFilm,
)
from experiment_videos.scene_choice import ChosenScene, Ending, SceneRole, SceneRule
from methods import SourceRepairs, TestThresholds
from tune import TunedOrders, TunedTask, aim_name

from costly_tries.video.look import ArmShapes, SceneLook
from costly_tries.video.measures import Measures
from costly_tries.video.replay import DamageCause, Reading, Replay
from costly_tries.video.words import (
    MethodName,
    describe_probe,
    describe_repair,
    describe_source,
    describe_symptom,
    join_words,
)

# %% pictures


@dataclass(kw_only=True)
class RunPictures(PictureSource):
    """
    The pictures of a replayed run of costly tries.
    """

    replay: Replay
    """
    The run.
    """

    arm_shapes: ArmShapes
    """
    The shapes of the arm.
    """

    width: int
    """
    How wide a picture is, in pixels.
    """

    height: int
    """
    How high a picture is, in pixels.
    """

    @cached_property
    def look(self) -> SceneLook:
        """
        :return: The scene as it is drawn.
        """
        return SceneLook(
            run=self.replay.run,
            arm_shapes=self.arm_shapes,
            width=self.width,
            height=self.height,
        )

    def draw_sample(self, *, index: int) -> np.ndarray:
        return self.look.draw(positions=self.recording.positions[index])


# %% the rule behind an action


@dataclass(kw_only=True)
class ReasonTeller:
    """
    Tells for one replayed run which saved rule or test led to each action.
    """

    replay: Replay
    """
    The run.
    """

    tuned: TunedTask
    """
    The tuned rules of its task.
    """

    orders: TunedOrders
    """
    Of these, the ones for the budget shown.
    """

    @property
    def method(self) -> MethodName:
        """
        :return: The method.
        """
        return MethodName(self.replay.method_name)

    @property
    def symptom(self) -> Symptom:
        """
        :return: How the first try ended for the robot.
        """
        return self.replay.reports[0].symptom

    @property
    def symptom_rule(self) -> str:
        """
        :return: The label of the first try the rule for the symptom asks for.
        """
        return self.orders.by_symptom[self.symptom.name][0]

    @property
    def planned_tests(self) -> tuple[str, ...]:
        """
        :return: The labels of the tests planned for the symptom.
        """
        return self.orders.worthwhile_tests[self.symptom.name].tests

    @property
    def found_sources(self) -> list[Source]:
        """
        :return: The causes the tests of the run named, read with the tuned limits.
        """
        return [
            source
            for report in self.test_reports
            if (source := self.tuned.thresholds.read(report=report)) is not None
        ]

    @property
    def test_reports(self) -> list[Report]:
        """
        :return: What the tests of the run measured.
        """
        return [report for report in self.replay.reports if report.symptom is None]

    def find_source_rule(self, *, sources: list[Source]) -> str:
        """
        :param sources: Causes.
        :return: The label of the first try the rules for these causes ask for together.
        """
        repairs = SourceRepairs(
            orders={
                Source(name): order for name, order in self.orders.by_source.items()
            }
        )
        return repairs.combine(sources=frozenset(sources))[0]

    @property
    def expected_try(self) -> str:
        """
        :return: The label of the try the rule on the screen asks for.
        """
        if self.method is MethodName.SOURCE_GIVEN:
            return self.find_source_rule(
                sources=list(self.replay.counted.case.sources)
            )
        if self.method is MethodName.TESTS and self.found_sources:
            return self.find_source_rule(sources=self.found_sources)
        return self.symptom_rule

    # %% words

    def tell_action(self, *, label: str) -> str:
        """
        :param label: The label of an action after the failed first try.
        :return: What the robot does.
        """
        action = Action.from_label(label=label)
        if action.test is not None:
            number = self.planned_tests.index(label) + 1
            return (
                f"Test {number} of {len(self.planned_tests)}: "
                f"{describe_probe(probe=action.test)}"
            )
        repairs = [
            describe_repair(repair=repair)
            for repair in Repair
            if repair in action.repairs
        ]
        if len(repairs) == len(Repair.available(task=self.tuned.task)):
            return f"Second try, all repairs: {join_words(words=repairs)}"
        return f"Second try: {join_words(words=repairs)}"

    def tell_reason(self, *, label: str) -> str:
        """
        :param label: The label of an action after the failed first try.
        :return: The rule or test behind it.
        """
        ended = f"“{describe_symptom(symptom=self.symptom)}”"
        if self.method is MethodName.SYMPTOM_ORDER:
            return f"its rule for {ended}, the best one on the practice cases."
        if self.method is MethodName.SOURCE_GIVEN:
            sources = list(self.replay.counted.case.sources)
            named = join_words(words=[describe_source(source=item) for item in sources])
            rule = (
                "These are its rules for both"
                if len(sources) > 1
                else "This is its rule for it"
            )
            return f"it was told that {named}. {rule}."
        if Action.from_label(label=label).test is not None:
            return self.tell_test_reason(label=label, ended=ended)
        found = self.found_sources
        if not found:
            return (
                f"the tests found nothing. So it uses the rule robot's rule for {ended}."
            )
        named = join_words(words=[describe_source(source=item) for item in found])
        rule = (
            "These are its rules for both"
            if len(found) > 1
            else "This is its rule for it"
        )
        return f"the tests found that {named}. {rule}."

    def tell_test_reason(self, *, label: str, ended: str) -> str:
        """
        :param label: The label of a test.
        :param ended: How the first try ended, in words.
        :return: Why it is done, and what the test before it measured.
        """
        number = self.planned_tests.index(label)
        if number == 0:
            return f"its plan for {ended} is to test first."
        return f"its plan. {self.tell_measured(report=self.test_reports[number - 1])}"

    def tell_measured(self, *, report: Report) -> str:
        """
        :param report: What a test measured.
        :return: The value, its limit and what that means.
        """
        reading = TestReading.find(
            report=report, thresholds=self.tuned.thresholds
        )
        source = self.tuned.thresholds.read(report=report)
        side = "over" if reading.value > reading.limit else "under"
        verdict = "all right" if source is None else describe_source(source=source)
        return (
            f"Last test: {reading.words} {reading.value:.1f} {reading.unit}, "
            f"{side} the limit of {reading.limit:.1f}: {verdict}."
        )


@dataclass(kw_only=True, frozen=True)
class TestReading:
    """
    The deciding value of a test.
    """

    __test__ = False

    words: str
    """
    What was measured.
    """

    value: float
    """
    The value.
    """

    limit: float
    """
    From where on it counts as a find.
    """

    unit: str
    """
    The unit of both.
    """

    @classmethod
    def find(cls, *, report: Report, thresholds: TestThresholds) -> TestReading:
        """
        :param report: What a test measured.
        :param thresholds: The tuned limits.
        :return: The value that decides.
        """
        found = report.measurements
        probe = Action.from_label(label=report.action).test
        if probe is Probe.COMPARE_CAMERAS:
            return cls(
                words="cameras",
                value=found["cameras_apart_mm"],
                limit=thresholds.cameras_apart_mm,
                unit="mm apart",
            )
        if probe is Probe.TOUCH_POST:
            return cls(
                words="fingers",
                value=found["fingers_off_mm"],
                limit=thresholds.fingers_off_mm,
                unit="mm off",
            )
        if probe is Probe.SHAKE_ARM:
            return cls(
                words="shaking",
                value=found["wrist_shaking_after_swing_n"],
                limit=thresholds.wrist_shaking_after_swing_n,
                unit="N",
            )
        if probe is Probe.LOOK_AT_PLACE:
            return cls(
                words="height",
                value=found["height_on_place_1_mm"],
                limit=thresholds.height_on_place_1_mm,
                unit="mm",
            )
        return cls(
            words="drawer gave way",
            value=found["moved_out_mm"],
            limit=thresholds.play_mm,
            unit="mm",
        )


# %% films


@dataclass(kw_only=True)
class FilmMaker:
    """
    Makes the films of the cases the scene rule draws.
    """

    picture_folder: Path
    """
    Where drawn pictures are kept.
    """

    arm_shapes: ArmShapes
    """
    The shapes of the arm.
    """

    measures: Measures = field(default_factory=Measures)
    """
    The counted cases.
    """

    scene_rule: SceneRule = field(
        default=SceneRule(
            favoured_method=MethodName.SOURCE_GIVEN,
            strongest_rival=MethodName.SYMPTOM_ORDER,
            seed=3001,
        )
    )
    """
    The rule that draws the cases, as written down before any was drawn.
    """

    shown_after_damage: float = 3.0
    """
    How many seconds of the run are shown after something broke.
    """

    replays: dict[tuple[str, MethodName], Replay] = field(
        init=False, default_factory=dict
    )
    """
    The runs simulated so far.
    """

    @cached_property
    def scenes(self) -> dict[SceneRole, ChosenScene]:
        """
        :return: The cases drawn.
        """
        chosen = self.scene_rule.choose_scenes(cases=self.measures.list_endings())
        return {scene.role: scene for scene in chosen}

    @property
    def shown_methods(self) -> tuple[MethodName, ...]:
        """
        :return: The methods shown side by side, from left to right.
        """
        return (MethodName.SYMPTOM_ORDER, MethodName.TESTS, MethodName.SOURCE_GIVEN)

    def find_replay(self, *, role: SceneRole, method: MethodName) -> Replay:
        """
        :param role: Why a case is shown.
        :param method: A method.
        :return: Its run on that case, simulated again.
        :raises ReplayDiffers: If it does not end as the counted run.
        """
        case_name = self.scenes[role].case_name
        if (case_name, method) not in self.replays:
            replay = self.measures.runs.replay(case_name=case_name, method_name=method)
            if not replay.equals_counted_run:
                raise ReplayDiffers(case_name=case_name, method_name=method)
            self.replays[case_name, method] = replay
        return self.replays[case_name, method]

    def make_teller(self, *, replay: Replay) -> ReasonTeller:
        """
        :param replay: A run.
        :return: What tells the rules behind it.
        """
        tuned = TunedTask.load(task=replay.counted.case.task)
        return ReasonTeller(
            replay=replay,
            tuned=tuned,
            orders=tuned.orders[aim_name(aim=self.measures.runs.aim)],
        )

    # %% parts of a panel

    def make_pictures(self, *, replay: Replay, width: int, height: int) -> RunPictures:
        """
        :param replay: A run.
        :param width: How wide the pictures are, in pixels.
        :param height: How high they are, in pixels.
        :return: Its pictures, kept apart from those of any other look.
        """
        look = Path(__file__).with_name("look.py").read_bytes()
        name = f"{replay.case_name} {replay.method_name} {width}x{height}"
        folder = f"{name} {sha256(look).hexdigest()[:8]}".replace(" ", "_")
        return RunPictures(
            recording=replay.recording,
            folder=self.picture_folder / folder,
            replay=replay,
            arm_shapes=self.arm_shapes,
            width=width,
            height=height,
        )

    @staticmethod
    def list_sensors() -> list[SensorDisplay]:
        """
        :return: The signals shown.
        """
        return [
            SensorDisplay(
                reading_name=Reading.WRIST_FORCE, words="Force at wrist", unit="N"
            ),
            SensorDisplay(
                reading_name=Reading.FINGER_OPENING, words="Fingers, last read", unit="mm"
            ),
        ]

    @staticmethod
    def tell_ending(*, replay: Replay) -> RunEnding:
        """
        :param replay: A run.
        :return: How it ended, for the viewer.
        """
        recording = replay.recording
        begin = recording.actions[1].start
        report = replay.reports[-1]
        thing = "Cup" if replay.counted.case.task is Task.CUP else "Handle"
        if report.damaged:
            what = {
                DamageCause.TOO_MUCH_FORCE: {
                    "Cup": "crushed",
                    "Handle": "torn off",
                }[thing],
                DamageCause.TIPPED_OVER: "tipped over",
                DamageCause.FELL: "fell",
            }[DamageCause(recording.damage_cause)]
            taken = recording.damage_second - begin
            return RunEnding(
                second=recording.damage_second,
                ending=Ending.DAMAGED,
                words=f"Damage: {thing.lower()} {what} after {taken:.0f} s",
            )
        second = recording.actions[-1].end
        if report.solved:
            return RunEnding(
                second=second,
                ending=Ending.SOLVED,
                words=f"Solved after {second - begin:.0f} s",
            )
        return RunEnding(second=second, ending=Ending.OPEN, words="Not solved")

    def make_panel(
        self, *, replay: Replay, width: int = 584, height: int = 384
    ) -> RunPanel:
        """
        :param replay: A run.
        :param width: How wide the pictures are, in pixels.
        :param height: How high they are, in pixels.
        :return: What the viewer sees of it after the failed first try.
        """
        teller = self.make_teller(replay=replay)
        ending = self.tell_ending(replay=replay)
        actions = replay.recording.actions[1:]
        end = actions[-1].end
        if ending.ending is Ending.DAMAGED:
            end = min(end, ending.second + self.shown_after_damage)
        return RunPanel(
            title=teller.method.words,
            knowledge=teller.method.knowledge,
            color=teller.method.color,
            pictures=self.make_pictures(replay=replay, width=width, height=height),
            notes=[
                PanelNote(
                    second=action.start,
                    action_words=teller.tell_action(label=action.label),
                    reason_words=teller.tell_reason(label=action.label),
                )
                for action in actions
            ],
            sensors=self.list_sensors(),
            ending=ending,
            start=actions[0].start,
            end=end,
        )

    # %% whole films

    def tell_causes(self, *, role: SceneRole) -> str:
        """
        :param role: Why a case is shown.
        :return: What is wrong in it.
        """
        tree = self.measures.runs.find_tree(case_name=self.scenes[role].case_name)
        return join_words(
            words=[describe_source(source=item) for item in tree.case.sources]
        )

    def make_side_by_side(
        self, *, role: SceneRole, title: str, speed: float
    ) -> SideBySideFilm:
        """
        :param role: Why a case is shown.
        :param title: What is seen.
        :param speed: How much faster than the run the film is.
        :return: The methods beside each other on that case.
        """
        scene = self.scenes[role]
        pool = {
            SceneRole.TYPICAL_SUCCESS: "cases that rule and told robot both solved",
            SceneRole.TYPICAL_FAILURE: f"{scene.task_name} cases that rule and told robot both failed",
            SceneRole.METHODS_DIFFER: "cases that only one of rule and told robot solved",
        }[role]
        return SideBySideFilm(
            title=title,
            subtitle=(
                f"What is wrong: {self.tell_causes(role=role)}. "
                f"Drawn by lot from {scene.pool_size} {pool}."
            ),
            panels=[
                self.make_panel(replay=self.find_replay(role=role, method=method))
                for method in self.shown_methods
            ],
            speed=speed,
        )

    def make_first_try(self, *, title: str, subtitle: str, speed: float) -> CloseFilm:
        """
        :param title: What is seen.
        :param subtitle: What is said below the title.
        :param speed: How much faster than the run the film is.
        :return: The failed first try of the case in which the methods differ.
        """
        replay = self.find_replay(
            role=SceneRole.METHODS_DIFFER, method=MethodName.SOURCE_GIVEN
        )
        first = replay.recording.actions[0]
        lift = replay.recording.find_measurement(name="opening_after_lift_mm")
        panel = RunPanel(
            title="First try",
            knowledge="as planned, without any repair",
            color="#191919",
            pictures=self.make_pictures(replay=replay, width=1200, height=780),
            notes=[
                PanelNote(
                    second=first.start,
                    action_words="Take the cup and put it on the tray",
                    reason_words="this is its plan when it knows of no trouble.",
                ),
                PanelNote(
                    second=lift.second,
                    action_words="The fingers are empty",
                    reason_words=(
                        "the fingers closed further while lifting. "
                        f"The cup {describe_symptom(symptom=Symptom.LOST_GRIP)}. "
                        "The robot does not know the cause."
                    ),
                ),
            ],
            sensors=self.list_sensors(),
            ending=RunEnding(
                second=lift.second, ending=Ending.OPEN, words="First try failed"
            ),
            start=first.start,
            end=first.end,
        )
        return CloseFilm(
            title=title, subtitle=subtitle, panels=[panel], speed=speed
        )

    def make_close_look(
        self,
        *,
        role: SceneRole,
        method: MethodName,
        title: str,
        subtitle: str,
        before: float,
    ) -> CloseFilm:
        """
        :param role: Why a case is shown.
        :param method: A method that broke something there.
        :param title: What is seen.
        :param subtitle: What is said below the title.
        :param before: How many seconds before the damage it starts.
        :return: The moment of the damage at real speed.
        """
        panel = self.make_panel(
            replay=self.find_replay(role=role, method=method), width=1200, height=780
        )
        panel.start = panel.ending.second - before
        return CloseFilm(
            title=title, subtitle=subtitle, panels=[panel], speed=1
        )
