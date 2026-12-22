"""
The robot's side: a hand-written pick-and-place controller that knows only what
:class:`~sensors.RobotSensors` tells it, and the trace it keeps.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from enum import StrEnum

import numpy as np
from scipy.spatial.transform import Rotation

from faults import FaultKind, PlanMistake, RunSetting
from real_world import Detection, Reading, RealWorld
from sensors import RobotSensors

# %% the plan


class Step(StrEnum):
    """
    The steps a plan is made of.
    """

    LOOK = "look"
    MOVE_ABOVE = "move_above_object"
    LOOK_AGAIN = "look_again"
    DESCEND = "descend"
    CLOSE = "close_fingers"
    LIFT = "lift"
    LOOK_LIFTED = "look_after_lift"
    TRANSFER = "transfer"
    LOWER = "lower"
    OPEN = "open_fingers"
    RETREAT = "retreat"
    LOOK_PLACED = "look_at_the_end"


def reference_plan() -> list[Step]:
    """
    :return: The right plan.
    """
    return list(Step)


def mistaken_plan(*, mistake: PlanMistake) -> list[Step]:
    """
    :param mistake: What is wrong with the plan.
    :return: The plan with that mistake.
    """
    plan = reference_plan()
    missing = {
        PlanMistake.CLOSE_MISSING: Step.CLOSE,
        PlanMistake.LIFT_MISSING: Step.LIFT,
        PlanMistake.OPEN_MISSING: Step.OPEN,
    }
    if mistake in missing:
        plan.remove(missing[mistake])
        return plan
    first, second = {
        PlanMistake.CLOSE_BEFORE_DESCEND: (Step.DESCEND, Step.CLOSE),
        PlanMistake.LOWER_BEFORE_TRANSFER: (Step.TRANSFER, Step.LOWER),
    }[mistake]
    here, there = plan.index(first), plan.index(second)
    plan[here], plan[there] = plan[there], plan[here]
    return plan


# %% the robot's settings


@dataclass(kw_only=True, frozen=True)
class RobotSettings:
    """
    What the robot can change about how it acts.
    """

    plan: tuple[Step, ...]
    """
    The steps it performs.
    """

    closing_width: float = 0.0
    """
    The opening it closes its fingers to, in metres; the fingers stop earlier on an
    object.
    """

    grip_force: float = 10.0
    """
    How hard each finger may squeeze, in newtons.
    """

    speed: float = 0.25
    """
    How fast its commanded position moves, in metres per second.
    """

    settling_time: float = 0.7
    """
    How long it waits at the end of each motion, in seconds.
    """

    tool_offset_error: tuple[float, float, float] = (0.0, 0.0, 0.0)
    """
    How far its idea of where its fingertips are is off; the robot does not know this.
    """

    uses_wrist_camera: bool = False
    """
    Whether it takes the object's pose from the wrist camera once it is above it.
    """

    @classmethod
    def from_run_setting(
        cls, *, setting: RunSetting, generator: np.random.Generator
    ) -> RobotSettings:
        """
        :param setting: The faults of the run.
        :param generator: Draws the small tool offset error every run has.
        :return: The settings the robot starts that run with.
        """
        offset = np.array([*generator.normal(0, 0.001, size=2), 0.0])
        wrong_offset = setting.fault_of_kind(kind=FaultKind.WRONG_TOOL_OFFSET)
        wrong_width = setting.fault_of_kind(kind=FaultKind.WRONG_CLOSING_WIDTH)
        wrong_plan = setting.fault_of_kind(kind=FaultKind.WRONG_PLAN)
        if wrong_offset:
            offset[:2] += wrong_offset.planar_direction * wrong_offset.scaled(
                weakest=0.03, strongest=0.06
            )
        return cls(
            plan=tuple(
                mistaken_plan(mistake=list(PlanMistake)[wrong_plan.variant % 5])
                if wrong_plan
                else reference_plan()
            ),
            closing_width=(
                wrong_width.scaled(weakest=0.052, strongest=0.07)
                if wrong_width
                else 0.0
            ),
            tool_offset_error=(float(offset[0]), float(offset[1]), 0.0),
        )


# %% the trace


@dataclass(kw_only=True)
class StepRecord:
    """
    What the robot recorded during one step.
    """

    step: str
    """
    The step.
    """

    readings: list[Reading] = field(default_factory=list)
    """
    The sensor readings that arrived during it.
    """

    detection: Detection | None = None
    """
    What a look returned; None for a step that is no look or saw nothing.
    """


@dataclass(kw_only=True)
class Bystander:
    """
    Another actor who disturbs the can once, at a moment the robot is not told.
    """

    world: RealWorld
    """
    The real world.
    """

    has_acted: bool = False
    """
    Whether it has disturbed the can already.
    """

    pull_steps_left: int = 0
    """
    Control steps for which it still pulls the can.
    """

    def act_during(self, *, step: Step, progress: float) -> None:
        """
        :param step: The step the robot is in.
        :param progress: How much of it has passed, from 0 to 1.
        """
        if self.pull_steps_left:
            self.pull_steps_left -= 1
            if not self.pull_steps_left:
                self.world.finish_taking_can()
            return
        if self.has_acted or progress < 0.5:
            return
        pushed = self.world.setting.fault_of_kind(kind=FaultKind.OBJECT_PUSHED)
        taken = self.world.setting.fault_of_kind(kind=FaultKind.OBJECT_TAKEN)
        if pushed and step is (Step.MOVE_ABOVE, Step.DESCEND)[pushed.variant % 2]:
            self.world.push_can(
                displacement=pushed.planar_direction
                * pushed.scaled(weakest=0.04, strongest=0.09)
            )
            self.has_acted = True
        if (
            taken
            and step is ((Step.TRANSFER, Step.LIFT, Step.MOVE_ABOVE)[taken.variant % 3])
        ):
            self.world.pull_can_away()
            self.pull_steps_left = 8
            self.has_acted = True


# %% acting


@dataclass(kw_only=True)
class Robot:
    """
    Performs a plan step by step, open loop between its looks.
    """

    world: RealWorld
    """
    The real world, reached only by commands.
    """

    sensors: RobotSensors
    """
    Its sensors.
    """

    settings: RobotSettings
    """
    How it acts.
    """

    bystander: Bystander
    """
    The other actor, told which step the robot is in so that it can disturb it.
    """

    records: list[StepRecord] = field(default_factory=list)
    """
    What it recorded, one entry per step.
    """

    placing_position: np.ndarray = field(
        default_factory=lambda: np.array([0.1975, 0.4025, 0.862])
    )
    """
    Where the can's centre goes: the middle of its compartment.
    """

    travelling_height: float = 1.08
    """
    The height of the fingertips when moving sideways, in metres.
    """

    grasping_height: float = 0.02
    """
    How far above an object's centre it grasps, so that the palm stays clear, in metres.
    """

    correction_gain: float = 0.12
    """
    The share of the remaining position error it adds to its command at every step.
    """

    largest_correction: float = 0.03
    """
    The most it adds to its command along one axis, in metres.
    """

    correction: np.ndarray = field(default_factory=lambda: np.zeros(3), init=False)
    """
    What it adds to its command to remove the arm's remaining error.
    """

    commanded_position: np.ndarray = field(init=False)
    """
    Where it last told its fingertips to be.
    """

    home_position: np.ndarray = field(init=False)
    """
    Where its fingertips were at the start, at the travelling height.
    """

    commanded_opening: float = field(default=0.08, init=False)
    """
    The opening it last asked for.
    """

    downward_rotation: Rotation = field(init=False)
    """
    The orientation of a hand that points down.
    """

    yaw: float = field(default=0.0, init=False)
    """
    The turn of the hand about the vertical.
    """

    believed_object: Detection | None = field(default=None, init=False)
    """
    Where it takes the can to be.
    """

    def __post_init__(self) -> None:
        site = self.world.environment.robots[0].part_controllers["right"]
        self.downward_rotation = Rotation.from_matrix(site.ref_ori_mat)
        self.commanded_position = self.world.true_fingertip_position + np.array(
            self.settings.tool_offset_error
        )
        self.home_position = self.commanded_position.copy()
        self.home_position[2] = self.travelling_height

    # %% commands

    def hold(self, *, step: Step | str, seconds: float) -> None:
        """
        Keeps the last command for some time.
        """
        self.move_to(step=step, target=self.commanded_position, seconds=seconds)

    def move_to(
        self, *, step: Step | str, target: np.ndarray, seconds: float | None = None
    ) -> None:
        """
        Moves the commanded fingertip position to ``target`` in a straight line.

        :param step: The step it belongs to.
        :param target: Where to go, in the robot's own belief.
        :param seconds: How long to take; by the robot's speed if None.
        """
        start = self.commanded_position.copy()
        if seconds is None:
            seconds = np.linalg.norm(target - start) / self.settings.speed
        moving = max(int(seconds * self.world.control_frequency), 1)
        settling = int(self.settings.settling_time * self.world.control_frequency)
        rotation = Rotation.from_euler("z", self.yaw) * self.downward_rotation
        for index in range(1, moving + settling + 1):
            progress = index / (moving + settling)
            if isinstance(step, Step):
                self.bystander.act_during(step=step, progress=progress)
            self.commanded_position = start + (target - start) * min(index / moving, 1)
            self.world.step(
                fingertip_position=self.commanded_position
                + self.correction
                - np.array(self.settings.tool_offset_error),
                rotation_vector=rotation.as_rotvec(),
                opening=self.commanded_opening,
                grip_force=self.settings.grip_force,
            )
            reading = self.sensors.read(
                commanded_position=self.commanded_position,
                commanded_opening=self.commanded_opening,
                tool_offset_error=np.array(self.settings.tool_offset_error),
            )
            self.records[-1].readings.append(reading)
            if index > moving:
                self.correction = np.clip(
                    self.correction
                    + self.correction_gain
                    * (reading.commanded_position - reading.measured_position),
                    -self.largest_correction,
                    self.largest_correction,
                )

    def begin(self, *, step: str) -> StepRecord:
        """
        :return: A new record for ``step``.
        """
        self.records.append(StepRecord(step=step))
        return self.records[-1]

    def turn_across(self, *, long_axis: np.ndarray) -> None:
        """
        Turns the hand so that its fingers close across an object lying on its side.
        """
        self.yaw = 0.0
        if abs(long_axis[2]) > 0.7:
            return
        closing = self.downward_rotation.as_matrix()[:, 1][:2]
        across = np.array([-long_axis[1], long_axis[0]])
        angle = np.arctan2(*across[::-1]) - np.arctan2(*closing[::-1])
        self.yaw = float((angle + np.pi / 2) % np.pi - np.pi / 2)

    # %% the plan

    def look(self, *, attempts: int = 3) -> Detection | None:
        """
        :return: What the fixed camera reports, looking again when it reports nothing.
        """
        for _ in range(attempts):
            detection = self.sensors.look_with_fixed_camera()
            if detection is not None:
                return detection
        return None

    def go_to_ready_pose(self) -> None:
        """
        Opens the fingers and rises to the travelling height.
        """
        self.begin(step="get_ready")
        self.commanded_opening = 0.08
        self.hold(step="get_ready", seconds=0.5)
        up = self.commanded_position.copy()
        up[2] = self.travelling_height
        self.move_to(step="get_ready", target=up)

    def return_home(self) -> None:
        """
        Rises and drives back to where the arm stood at the start, so that its elbow is
        bent again, and forgets the correction of the last motion.
        """
        self.yaw = 0.0
        self.go_to_ready_pose()
        self.move_to(step="get_ready", target=self.home_position)
        self.correction = np.zeros(3)

    def perform_plan(self) -> None:
        """
        Performs every step of the plan; ends early if it does not see the can at first.
        """
        for step in self.settings.plan:
            self.begin(step=step)
            self.perform_step(step=step)
            if self.believed_object is None:
                return

    def perform_step(self, *, step: Step) -> None:
        """
        :param step: The step to perform.
        """
        if step in (Step.LOOK, Step.LOOK_AGAIN, Step.LOOK_LIFTED, Step.LOOK_PLACED):
            self.records[-1].detection = self.look()
            if step is Step.LOOK:
                self.believed_object = self.records[-1].detection
            if step is Step.LOOK_AGAIN and self.settings.uses_wrist_camera:
                self.believe_wrist_camera()
            return
        if step in (Step.CLOSE, Step.OPEN):
            closing = step is Step.CLOSE
            self.commanded_opening = self.settings.closing_width if closing else 0.08
            self.hold(step=step, seconds=0.6)
            return
        target = self.commanded_position.copy()
        if step is Step.MOVE_ABOVE:
            self.turn_across(long_axis=self.believed_object.long_axis)
            target[:2] = self.believed_object.position[:2]
            target[2] = self.travelling_height
        if step is Step.DESCEND:
            target = self.believed_object.position.copy()
            target[2] = max(target[2] + self.grasping_height, 0.845)
        if step in (Step.LIFT, Step.RETREAT):
            target[2] = self.travelling_height
        if step is Step.TRANSFER:
            target[:2] = self.placing_position[:2]
        if step is Step.LOWER:
            target[2] = self.placing_position[2] + self.grasping_height + 0.005
        self.move_to(step=step, target=target)

    def believe_wrist_camera(self) -> None:
        """
        Takes the can's pose from the wrist camera, searching around the hand if the
        can is not below it, and moves above it.
        """
        for attempt in range(5):
            seen = self.sensors.look_with_wrist_camera()
            can = next((found for found in seen if found.label == "Can"), None)
            if can is not None:
                self.believed_object = can
                self.turn_across(long_axis=can.long_axis)
                above = np.array([*can.position[:2], self.travelling_height])
                self.move_to(step="search", target=above)
                return
            if attempt == 4:
                return
            around = self.believed_object.position + 0.09 * np.array(
                [(1, 0, 0), (0, 1, 0), (-1, 0, 0), (0, -1, 0)][attempt]
            )
            around[2] = self.travelling_height
            self.move_to(step="search", target=around)

    def adapt(self, **changes: object) -> None:
        """
        :param changes: The settings to change.
        """
        self.settings = replace(self.settings, **changes)


# %% one run


@dataclass(kw_only=True)
class Run:
    """
    A world and the robot acting in it.
    """

    setting: RunSetting
    """
    The seed and the faults.
    """

    keeps_pictures: bool = False
    """
    Whether to render pictures along the way.
    """

    world: RealWorld = field(init=False)
    """
    The real world.
    """

    robot: Robot = field(init=False)
    """
    The robot.
    """

    def __post_init__(self) -> None:
        self.world = RealWorld(
            setting=self.setting, frames=[] if self.keeps_pictures else None
        )
        self.robot = Robot(
            world=self.world,
            sensors=RobotSensors(world=self.world),
            settings=RobotSettings.from_run_setting(
                setting=self.setting, generator=self.world.generator
            ),
            bystander=Bystander(world=self.world),
        )

    def perform(self) -> bool:
        """
        Lets the robot do the task once.

        :return: Whether the raw state says it succeeded.
        """
        self.robot.go_to_ready_pose()
        self.robot.sensors.zero_wrist_force()
        self.robot.records.clear()
        self.robot.perform_plan()
        return self.wait_and_judge()

    def wait_and_judge(self) -> bool:
        """
        Holds the arm still for a moment.

        :return: Whether the raw state says the task is done.
        """
        earlier_position = self.world.true_position(label="Can")
        self.robot.begin(step="wait")
        self.robot.hold(step="wait", seconds=0.5)
        return self.world.judge_success(earlier_position=earlier_position)

    def save(self) -> Checkpoint:
        """
        :return: Where things stand now.
        """
        return Checkpoint(
            physics=self.world.save_state(),
            robot={
                name: vars(self.robot)[name]
                for name in (
                    "settings",
                    "correction",
                    "commanded_position",
                    "commanded_opening",
                    "yaw",
                    "believed_object",
                )
            },
            removed=self.world.removed,
            bystander_has_acted=self.robot.bystander.has_acted,
        )

    def return_to(self, *, checkpoint: Checkpoint, seed: int) -> None:
        """
        Puts the world and the robot back to where they stood, for trying another way.

        :param checkpoint: What :meth:`save` returned.
        :param seed: The seed of the sensor noise from here on.
        """
        self.world.restore_state(state=checkpoint.physics, seed=seed)
        self.world.removed = checkpoint.removed
        self.robot.bystander.has_acted = checkpoint.bystander_has_acted
        self.robot.bystander.pull_steps_left = 0
        self.robot.records = []
        vars(self.robot).update(checkpoint.robot)


@dataclass(kw_only=True)
class Checkpoint:
    """
    Where a run stood at one moment.
    """

    physics: np.ndarray
    """
    The full physics state.
    """

    robot: dict[str, object]
    """
    The robot's own state by field name.
    """

    removed: bool
    """
    Whether the can had been taken away.
    """

    bystander_has_acted: bool
    """
    Whether the other actor had already acted.
    """
