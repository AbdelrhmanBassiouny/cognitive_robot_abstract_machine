"""
Taking a cup with a drink from the worktop to a tray.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import mujoco
import numpy as np
from actions import Probe, Repair, Report, Symptom
from cases import Source
from robot import Fingertips, StopReason
from task_run import Manner, TaskRun

# %% the run


@dataclass(kw_only=True)
class CupRun(TaskRun):
    """
    A case of the cup task.
    """

    usual_grip_force: float = 8.0
    """
    The force of each finger on the cup in newtons.
    """

    hard_grip_force: float = 24.0
    """
    The force of each finger when squeezing harder.
    """

    grasp_height: float = 0.085
    """
    The height of the fingertips above the cup's foot when grasping, in metres.
    """

    cup_width: float = 0.068
    """
    The diameter of the cup in metres.
    """

    wall_stiffness: float = 4000.0
    """
    How hard the cup's wall resists a finger, in newtons per metre.
    """

    touch_limit: float = 7.0
    """
    The force in newtons at which the way to the cup is broken off.
    """

    spill_uprightness: float = 0.866
    """
    The cosine of the tilt at which the drink spills: 30 degrees.
    """

    spill_speed: float = 0.9
    """
    The falling speed in metres per second at which it spills: a free fall of 4 cm.
    """

    level_tilt: float = 3.0
    """
    The tilt in degrees up to which the cup counts as standing level.
    """

    place_radius: float = 0.03
    """
    How far from the middle of a place the cup may stand, in metres.
    """

    tray_height: float = 0.008
    """
    The height of the tray's surface in metres.
    """

    bump_speed: float = field(init=False)
    """
    The speed in metres per second a bump will still give the cup; 0 once it has.
    """

    bump_direction: np.ndarray = field(init=False)
    """
    The direction of that bump.
    """

    cup_body: int = field(init=False)
    """
    The number of the cup's body in the scene.
    """

    cup_speeds: int = field(init=False)
    """
    Where the cup's six speeds begin among all speeds of the scene.
    """

    # %% scene

    @property
    def home(self) -> np.ndarray:
        return np.array([0.5, 0.05, 0.34])

    @property
    def post(self) -> np.ndarray:
        return np.array([0.45, -0.4, 0.25])

    @property
    def places(self) -> np.ndarray:
        """
        :return: The middles of the two places on the tray.
        """
        return np.array([[0.62, 0.24, 0.0], [0.62, 0.40, 0.0]])

    @property
    def changing_fields(self) -> tuple[str, ...]:
        return super().changing_fields + ("bump_speed",)

    def set_up_scene(self, *, generator: np.random.Generator) -> None:
        self.bump_speed = 0.0
        self.apply_common_problems(
            camera_shift=(0.012, 0.035),
            hand_offset=(0.009, 0.02),
            shift_axes=(0, 1),
            generator=generator,
            everyday_friction=(0.45, 0.7),
            slippery_friction=(0.2, 0.07),
        )
        for pad in (Fingertips.LEFT_PAD, Fingertips.RIGHT_PAD):
            self.model.geom(pad).solref[:] = (-self.wall_stiffness, -40.0)
        mass = generator.uniform(0.25, 0.45)
        overfull = self.case.find_problem(source=Source.OVERFULL)
        if overfull is not None:
            mass = overfull.scaled(weakest=0.9, strongest=1.5)
        cup = self.model.body("cup")
        cup.inertia = cup.inertia * mass / cup.mass
        cup.mass = mass
        start = [generator.uniform(0.55, 0.72), generator.uniform(-0.3, -0.05)]
        self.data.joint("cup").qpos[:3] = [*start, 0.0005]
        wobbly = self.case.find_problem(source=Source.WOBBLY)
        if wobbly is not None:
            pulse = 2 * np.pi * wobbly.scaled(weakest=1.5, strongest=0.8)
            total = float(self.model.body("base").subtreemass[0])
            self.model.jnt_stiffness[:2] = total * pulse**2
            self.model.dof_damping[:2] = 2 * 0.015 * total * pulse
        lid = self.case.find_problem(source=Source.PLACE_NOT_FLAT)
        if lid is not None:
            shape = self.model.geom("lid")
            half_height = lid.scaled(weakest=0.003, strongest=0.007)
            shape.size[2] = half_height
            shape.pos[:] = [
                0.03 * np.cos(lid.direction),
                -0.08 + 0.04 * np.sin(lid.direction),
                self.tray_height + half_height,
            ]
        bumped = self.case.find_problem(source=Source.BUMPED)
        if bumped is not None:
            self.bump_speed = bumped.scaled(weakest=0.5, strongest=0.8)
            self.bump_direction = np.array(
                [np.cos(bumped.direction), np.sin(bumped.direction)]
            )
        mujoco.mj_setConst(self.model, self.data)
        self.data.qpos[:] = self.model.qpos0
        self.data.joint("cup").qpos[:3] = [*start, 0.0005]
        self.mark_shapes(fragile_body="cup")
        self.cup_body = int(cup.id)
        self.cup_speeds = int(self.model.joint("cup").dofadr[0])

    def object_position(self) -> np.ndarray:
        return self.data.body("cup").xpos.copy()

    def reflection(self) -> np.ndarray:
        mirrored = self.case.find_problem(source=Source.MIRRORED)
        if mirrored is None or self.object_position()[1] > 0.12:
            return np.zeros(3)
        size = mirrored.scaled(weakest=0.012, strongest=0.025)
        return size * np.array(
            [np.cos(mirrored.direction), np.sin(mirrored.direction), 0.0]
        )

    @property
    def tilt(self) -> float:
        """
        :return: The true angle of the cup from upright in degrees.
        """
        upright = float(self.data.body("cup").xmat[8])
        return float(np.degrees(np.arccos(np.clip(upright, -1, 1))))

    # %% what happens in the world meanwhile

    def measure_contact_force(self, *, indices: list[int]) -> float:
        per_shape: dict[int, float] = {}
        wrench = np.zeros(6)
        for index in indices:
            mujoco.mj_contactForce(self.model, self.data, index, wrench)
            first, second = self.data.contact.geom[index]
            shape = int(first if self.is_robot[first] else second)
            per_shape[shape] = per_shape.get(shape, 0.0) + wrench[0]
        return max(per_shape.values(), default=0.0)

    def watch(self) -> None:
        super().watch()
        falling = float(self.data.qvel[self.cup_speeds + 2])
        upright = float(self.data.xmat[self.cup_body, 8])
        if falling < -self.spill_speed or upright < self.spill_uprightness:
            self.damaged = True

    def judge_solved(self) -> bool:
        position = self.object_position()
        speed = np.linalg.norm(self.data.joint("cup").qvel[:3])
        distance = np.linalg.norm((self.places - position)[:, :2], axis=1).min()
        return bool(
            self.tilt < self.level_tilt
            and distance < self.place_radius
            and abs(position[2] - self.tray_height) < 0.004
            and speed < 0.01
            and not self.robot_touches_object
        )

    # %% the task

    def move_near(self, *, seen: np.ndarray, manner: Manner) -> None:
        self.move_to(
            target=np.array([*seen[:2], 0.3]), speed=manner.travel_speed * manner.pace
        )

    def foot_height(self, *, seen: np.ndarray) -> float:
        """
        :param seen: Where the cup was seen.
        :return: The height of the surface it stands on there.
        """
        return self.tray_height if seen[1] > 0.14 else 0.0

    def choose_place(self, *, manner: Manner, report: Report) -> np.ndarray:
        """
        :param manner: Whether to check the places first.
        :param report: Gets the measured heights.
        :return: The middle of the place to use.
        """
        if Repair.CHECK_PLACE not in manner.repairs:
            return self.places[0]
        heights = self.measure_places(manner=manner)
        report.measurements |= {
            f"height_on_place_{index + 1}_mm": height * 1000
            for index, height in enumerate(heights)
        }
        return self.places[0 if heights[0] < 0.004 else int(np.argmin(heights))]

    def measure_places(self, *, manner: Manner) -> list[float]:
        """
        Looks at the tray from above.

        :param manner: How to move.
        :return: The height of what lies on each place, in metres.
        """
        middle = self.places.mean(axis=0)
        self.move_to(
            target=np.array([*middle[:2], 0.34]),
            speed=manner.travel_speed * manner.pace,
        )
        self.wait(seconds=self.seconds_per_look)
        lid = self.model.geom("lid")
        height = 2 * float(lid.size[2]) if lid.pos[2] > 0 else 0.0
        noise = self.generator.normal(0, 0.001, 2)
        return [float(abs(height + noise[0])), float(abs(noise[1]))]

    def grasp(
        self, *, seen: np.ndarray, manner: Manner, report: Report
    ) -> Symptom | None:
        """
        Goes down to the cup and closes the fingers.

        :param seen: Where the cup was seen.
        :param manner: How to do it.
        :param report: Gets the force on the way and the opening.
        :return: How it failed, None if something is between the fingers.
        """
        above = np.array([*seen[:2], 0.24])
        self.move_to(target=above, speed=manner.travel_speed * manner.pace)
        report.measurements["wrist_shaking_n"] = self.measure_shaking(seconds=0.3)
        hard = Repair.SQUEEZE_HARDER in manner.repairs
        self.set_grip_force(
            newtons=self.hard_grip_force if hard else self.usual_grip_force
        )
        down = above.copy()
        down[2] = self.foot_height(seen=seen) + self.grasp_height
        stop = self.move_to(
            target=down,
            speed=manner.approach_speed * manner.pace,
            force_limit=self.touch_limit,
        )
        if stop is StopReason.FORCE:
            report.measurements["height_when_touched_mm"] = float(self.goal[2] * 1000)
            return Symptom.TOUCHED_ON_THE_WAY
        self.opening_goal = 0.0
        self.wait(seconds=1.0)
        opening = self.read_opening()
        report.measurements["opening_after_closing_mm"] = opening * 1000
        return Symptom.CLOSED_ON_NOTHING if opening < 0.02 else None

    def measure_shaking(self, *, seconds: float) -> float:
        """
        :param seconds: How long to hold still and measure.
        :return: The largest sideways force on the wrist meanwhile, averaged over 50 ms.
        """
        forces = []
        for _ in range(round(seconds / self.seconds_per_step)):
            self.step()
            forces.append(self.read_force()[:2])
        smooth = np.array(forces)[: len(forces) // 5 * 5].reshape(-1, 5, 2).mean(axis=1)
        return float(np.linalg.norm(smooth, axis=1).max())

    def let_go(self, *, manner: Manner) -> None:
        """
        Opens the hand, rises and goes home.

        :param manner: How to move.
        """
        self.opening_goal = self.fully_open
        self.wait(seconds=0.8)
        up = self.goal.copy()
        up[2] = 0.3
        self.move_to(target=up, speed=manner.approach_speed * manner.pace)
        self.go_home(manner=manner)

    def try_task(self, *, manner: Manner, report: Report) -> Symptom:
        place = self.choose_place(manner=manner, report=report)
        seen = self.find_object(manner=manner, report=report)
        if self.bump_speed:
            self.data.joint("cup").qvel[:2] = self.bump_speed * self.bump_direction
            self.bump_speed = 0.0
        symptom = self.grasp(seen=seen, manner=manner, report=report)
        if symptom is not None:
            self.let_go(manner=manner)
            return symptom
        symptom = self.carry(place=place, manner=manner, report=report)
        self.let_go(manner=manner)
        after = self.look()
        report.measurements |= {
            f"afterwards_{axis}_mm": float(value * 1000)
            for axis, value in zip("xyz", after)
        }
        return symptom

    def carry(self, *, place: np.ndarray, manner: Manner, report: Report) -> Symptom:
        """
        Lifts the held cup, brings it to its place and puts it down.

        :param place: The middle of the place.
        :param manner: How to do it.
        :param report: Gets the openings and the load.
        :return: How it ended.
        """
        up = self.goal.copy()
        up[2] = 0.2
        slow = manner.approach_speed * manner.pace
        self.move_to(target=up, speed=slow)
        report.measurements["load_after_lift_n"] = -self.average_force(seconds=0.2)[2]
        opening = self.read_opening()
        report.measurements["opening_after_lift_mm"] = opening * 1000
        if opening < 0.02:
            return Symptom.LOST_GRIP
        over = np.array([*place[:2], 0.2])
        self.move_to(target=over, speed=manner.travel_speed * manner.pace)
        self.wait(seconds=0.3)
        opening = self.read_opening()
        report.measurements["opening_after_carrying_mm"] = opening * 1000
        if opening < 0.02:
            return Symptom.LOST_GRIP
        down = over.copy()
        down[2] = self.tray_height + self.grasp_height - 0.004
        self.move_to(
            target=down,
            speed=slow,
            force_limit=3.0,
            force_direction=np.array([0.0, 0.0, 1.0]),
        )
        report.measurements["height_when_put_down_mm"] = float(self.goal[2] * 1000)
        return Symptom.PUT_DOWN

    def average_force(self, *, seconds: float) -> np.ndarray:
        """
        :param seconds: How long to measure.
        :return: The mean force on the hand meanwhile.
        """
        forces = []
        for _ in range(round(seconds / self.seconds_per_step)):
            self.step()
            forces.append(self.read_force())
        return np.mean(forces, axis=0)

    # %% tests

    def probe(self, *, chosen: Probe) -> dict[str, float]:
        if chosen is Probe.SHAKE_ARM:
            return self.shake_arm()
        if chosen is Probe.LOOK_AT_PLACE:
            heights = self.measure_places(manner=Manner(repairs=frozenset()))
            self.go_home(manner=Manner(repairs=frozenset()))
            return {"height_on_place_1_mm": heights[0] * 1000}
        return self.lift_a_little()

    def shake_arm(self) -> dict[str, float]:
        """
        Swings the empty arm fast and stops.

        :return: How much the wrist still shakes.
        """
        far = self.home + np.array([0.0, 0.25, 0.0])
        self.move_to(target=far, speed=0.8)
        self.move_to(target=self.home, speed=0.8)
        shaking = self.measure_shaking(seconds=1.0)
        self.wait(seconds=3.0)
        return {"wrist_shaking_after_swing_n": shaking}

    def lift_a_little(self) -> dict[str, float]:
        """
        Lifts the cup 1 cm with the usual force and puts it back.

        :return: What was felt.
        """
        manner = Manner(repairs=frozenset({Repair.LOOK_CLOSER, Repair.MOVE_SLOWLY}))
        report = Report(action="")
        seen = self.find_object(manner=manner, report=report)
        symptom = self.grasp(seen=seen, manner=manner, report=report)
        found = {"cup_was_between_fingers": float(symptom is None)}
        if symptom is None:
            begin = self.goal.copy()
            before = self.read_opening()
            raised = begin + np.array([0.0, 0.0, 0.01])
            self.move_to(target=raised, speed=0.02)
            self.wait(seconds=1.0)
            load = -float(self.average_force(seconds=0.5)[2])
            found["load_n"] = load
            found["opening_change_mm"] = 1000 * (self.read_opening() - before)
            self.move_to(target=begin, speed=0.02)
        self.let_go(manner=Manner(repairs=frozenset()))
        return found
