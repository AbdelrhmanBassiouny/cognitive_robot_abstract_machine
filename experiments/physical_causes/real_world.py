"""
The real side: robosuite's published Panda, bins, objects and arm controller in MuJoCo.

Nothing of this repository's stack is imported here. The robot reaches this world only
through :class:`RobotInterface`; :meth:`RealWorld.judge_success` reads its raw state.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import mujoco
import numpy as np
import robosuite
from robosuite.controllers import load_composite_controller_config
from robosuite.environments.manipulation.pick_place import PickPlace

from faults import FaultKind, RunSetting

# %% what the robot's sensors return


@dataclass(kw_only=True)
class Detection:
    """
    The pose a camera reports for one object.
    """

    label: str
    """
    What the camera takes the object for.
    """

    position: np.ndarray
    """
    The reported centre of the object in the robot's world frame, in metres.
    """

    long_axis: np.ndarray
    """
    The reported direction of the object's long axis.
    """


@dataclass(kw_only=True)
class Reading:
    """
    What the robot's own sensors say at one control step.
    """

    time: float
    """
    Seconds since the start of the run.
    """

    commanded_position: np.ndarray
    """
    Where the robot told its fingertips to be.
    """

    measured_position: np.ndarray
    """
    Where the joint positions say its fingertips are, by its own tool offset.
    """

    commanded_opening: float
    """
    The finger opening it asked for, in metres.
    """

    measured_opening: float
    """
    The finger opening it measures, in metres.
    """

    wrist_force: np.ndarray
    """
    The force on the wrist beyond the empty hand's weight, in newtons, in the world
    frame.
    """

    joint_torques: np.ndarray
    """
    The motor torques, in newton metres.
    """


# %% the real world


@dataclass(kw_only=True)
class RealWorld:
    """
    One randomised scene with its faults, stepped at the robot's control rate.
    """

    setting: RunSetting
    """
    The seed and the faults.
    """

    control_frequency: int = 20
    """
    Commands per second the arm takes.
    """

    minimum_clearance: float = 0.17
    """
    The least distance between the can and any other object at the start, in metres.
    """

    environment: PickPlace = field(init=False)
    """
    The robosuite environment.
    """

    generator: np.random.Generator = field(init=False)
    """
    The source of the sensor noise.
    """

    detector_calibration_error: np.ndarray = field(init=False)
    """
    The constant error of the fixed camera in the table plane that every run has.
    """

    removed: bool = field(default=False, init=False)
    """
    Whether someone has taken the can out of the scene.
    """

    elapsed_steps: int = field(default=0, init=False)
    """
    Control steps since the start.
    """

    home_joints: np.ndarray = field(init=False)
    """
    The arm's joint angles at the start, in radians.
    """

    errors_at_home: list[float] = field(default_factory=list, init=False)
    """
    The largest joint error left after each drive home, in radians.
    """

    pending_readings: list[Reading] = field(default_factory=list, init=False)
    """
    Readings that have not reached the robot yet.
    """

    frames: list[np.ndarray] | None = field(default=None)
    """
    Rendered pictures, kept only if this is a list.
    """

    def __post_init__(self) -> None:
        self.generator = np.random.default_rng(self.setting.seed)
        controller = load_composite_controller_config(controller="BASIC", robot="Panda")
        controller["body_parts"]["right"].update(
            input_type="absolute", input_ref_frame="world"
        )
        self.environment = robosuite.make(
            "PickPlace",
            robots="Panda",
            controller_configs=controller,
            single_object_mode=0,
            use_camera_obs=False,
            has_offscreen_renderer=self.frames is not None,
            control_freq=self.control_frequency,
            ignore_done=True,
            seed=int(self.setting.seed % 2**31),
        )
        self._draw_scene_with_a_free_can()
        self._randomise_physics()
        self.detector_calibration_error = self.generator.normal(0, 0.003, size=2)
        self.home_joints = self.data.qpos[self.arm_joint_addresses].copy()

    # %% raw access

    @property
    def model(self) -> mujoco.MjModel:
        """
        :return: The raw MuJoCo model.
        """
        return self.environment.sim.model._model

    @property
    def data(self) -> mujoco.MjData:
        """
        :return: The raw MuJoCo state.
        """
        return self.environment.sim.data._data

    def true_position(self, *, label: str) -> np.ndarray:
        """
        :param label: An object.
        :return: Its true centre.
        """
        return self.data.body(f"{label}_main").xpos.copy()

    def true_long_axis(self, *, label: str) -> np.ndarray:
        """
        :param label: An object.
        :return: The true direction of its long axis.
        """
        return self.data.body(f"{label}_main").xmat.reshape(3, 3)[:, 2].copy()

    @property
    def true_fingertip_position(self) -> np.ndarray:
        """
        :return: The true point between the fingertips.
        """
        return self.data.site("gripper0_right_grip_site").xpos.copy()

    @property
    def arm_joint_addresses(self) -> np.ndarray:
        """
        :return: Where the arm's joint angles, and its joint speeds, are in the state.
        """
        return np.array(
            [
                self.model.joint(f"robot0_joint{index}").qposadr[0]
                for index in range(1, 8)
            ]
        )

    # %% setting up

    def _draw_scene_with_a_free_can(self) -> None:
        """
        Draws scenes until the can stands clear of the other objects.
        """
        while True:
            self.environment.reset()
            can = self.true_position(label="Can")[:2]
            others = [
                self.true_position(label=label)[:2]
                for label in ("Milk", "Bread", "Cereal")
            ]
            if min(np.linalg.norm(can - other) for other in others) > (
                self.minimum_clearance
            ):
                return

    def _randomise_physics(self) -> None:
        """
        Draws the can's mass and friction, applies the faults on them, and makes the
        can's friction the one that counts at its contacts.
        """
        mass = self.generator.uniform(0.25, 0.40)
        friction = self.generator.uniform(0.5, 0.8)
        heavy = self.setting.fault_of_kind(kind=FaultKind.HEAVY_OBJECT)
        slippery = self.setting.fault_of_kind(kind=FaultKind.SLIPPERY_OBJECT)
        sluggish = self.setting.fault_of_kind(kind=FaultKind.SLUGGISH_ARM)
        if heavy:
            mass = heavy.scaled(weakest=1.5, strongest=3.0)
        if slippery:
            friction = slippery.scaled(weakest=0.14, strongest=0.05)
        body = self.model.body("Can_main")
        ratio = mass / self.model.body_mass[body.id]
        self.model.body_mass[body.id] *= ratio
        self.model.body_inertia[body.id] *= ratio
        for geometry in range(self.model.ngeom):
            if self.model.geom_bodyid[geometry] == body.id:
                self.model.geom_priority[geometry] = 1
                self.model.geom_friction[geometry] = [friction, 0.01, 0.001]
        mujoco.mj_setConst(self.model, mujoco.MjData(self.model))
        if sluggish:
            arm = self.environment.robots[0].part_controllers["right"]
            arm.kp = arm.kp * sluggish.scaled(weakest=0.05, strongest=0.015)
            arm.kd = 2 * np.sqrt(arm.kp)

    # %% stepping

    def step(
        self,
        *,
        fingertip_position: np.ndarray,
        rotation_vector: np.ndarray,
        opening: float,
        grip_force: float,
    ) -> None:
        """
        Advances physics by one control step under one command.

        :param fingertip_position: Where the arm controller drives the grip site.
        :param rotation_vector: The orientation it drives it to.
        :param opening: The finger opening to go to, in metres.
        :param grip_force: The most force each finger may use, in newtons.
        """
        weak = self.setting.fault_of_kind(kind=FaultKind.WEAK_GRIPPER)
        ceiling = weak.scaled(weakest=2.4, strongest=1.0) if weak else 70.0
        force = min(grip_force, ceiling)
        for name, sign in (("1", 1.0), ("2", -1.0)):
            actuator = self.model.actuator(f"gripper0_right_gripper_finger_joint{name}")
            self.model.actuator_forcerange[actuator.id] = [-force, force]
        fraction = np.clip(opening / 0.08, 0, 1) * 2 - 1
        gripper = self.environment.robots[0].gripper["right"]
        gripper.current_action = np.array([fraction, -fraction])
        self.environment.step(
            np.concatenate([fingertip_position, rotation_vector, [0.0]])
        )
        self.elapsed_steps += 1
        if self.frames is not None and self.elapsed_steps % 4 == 0:
            self.frames.append(self.render())

    def drive_joints_home(self, *, seconds: float = 4.0) -> None:
        """
        Drives the arm's joints to where they were at the start, by motor torques only,
        and notes the error that is left. A sluggish arm is sluggish here too.

        :param seconds: How long to take.
        """
        joints = self.arm_joint_addresses
        motors = [self.model.actuator(f"robot0_torq_j{i}").id for i in range(1, 8)]
        sluggish = self.setting.fault_of_kind(kind=FaultKind.SLUGGISH_ARM)
        share = sluggish.scaled(weakest=0.05, strongest=0.015) if sluggish else 1.0
        stiffness = 400.0 * share
        start = self.data.qpos[joints].copy()
        steps_per_command = round(1 / self.control_frequency / self.model.opt.timestep)
        commands = int(seconds * self.control_frequency)
        mass = np.empty((self.model.nv, self.model.nv))
        for index in range(1, commands + 1):
            progress = min(index / (0.7 * commands), 1.0)
            target = start + (self.home_joints - start) * progress
            for _ in range(steps_per_command):
                mujoco.mj_fullM(self.model, mass, self.data.qM)
                wanted = (
                    stiffness * (target - self.data.qpos[joints])
                    - 2 * np.sqrt(stiffness) * self.data.qvel[joints]
                )
                torque = (
                    mass[np.ix_(joints, joints)] @ wanted + self.data.qfrc_bias[joints]
                )
                self.data.ctrl[motors] = np.clip(
                    torque, *self.model.actuator_ctrlrange[motors].T
                )
                mujoco.mj_step(self.model, self.data)
            self.elapsed_steps += 1
            if self.frames is not None and self.elapsed_steps % 4 == 0:
                self.frames.append(self.render())
        self.errors_at_home.append(
            float(np.abs(self.data.qpos[joints] - self.home_joints).max())
        )

    def render(self, *, width: int = 640, height: int = 480) -> np.ndarray:
        """
        :return: A picture of the scene from robosuite's front camera.
        """
        return self.environment.sim.render(
            camera_name="agentview", width=width, height=height
        )[::-1].copy()

    # %% other people

    def push_can(self, *, displacement: np.ndarray) -> None:
        """
        Knocks the can so that friction stops it after about ``displacement``.
        """
        body = self.model.body("Can_main")
        geometry = body.geomadr[0]
        distance = np.linalg.norm(displacement)
        speed = np.sqrt(2 * self.model.geom_friction[geometry, 0] * 9.81 * distance)
        velocity_address = self.model.jnt_dofadr[body.jntadr[0]]
        self.data.qvel[velocity_address : velocity_address + 2] = (
            displacement / distance * speed
        )

    def pull_can_away(self, *, force: float = 45.0) -> None:
        """
        Pulls the can up and to the side with a hand's force during one control step.
        """
        self.data.body("Can_main").xfrc_applied[:3] = [force * 0.6, 0.0, force * 0.8]

    def finish_taking_can(self) -> None:
        """
        Ends the pull and puts the can on the ground out of every camera's view.
        """
        body = self.model.body("Can_main")
        self.data.body("Can_main").xfrc_applied[:3] = 0
        position_address = self.model.jnt_qposadr[body.jntadr[0]]
        velocity_address = self.model.jnt_dofadr[body.jntadr[0]]
        self.data.qpos[position_address : position_address + 3] = [2.0, 0.0, 0.1]
        self.data.qvel[velocity_address : velocity_address + 6] = 0
        self.removed = True

    # %% snapshots

    def save_state(self) -> np.ndarray:
        """
        :return: The full physics state.
        """
        state = np.empty(
            mujoco.mj_stateSize(self.model, mujoco.mjtState.mjSTATE_INTEGRATION)
        )
        mujoco.mj_getState(
            self.model, self.data, state, mujoco.mjtState.mjSTATE_INTEGRATION
        )
        return state

    def restore_state(self, *, state: np.ndarray, seed: int) -> None:
        """
        :param state: What :meth:`save_state` returned.
        :param seed: The seed of the sensor noise from here on.
        """
        mujoco.mj_setState(
            self.model, self.data, state, mujoco.mjtState.mjSTATE_INTEGRATION
        )
        mujoco.mj_forward(self.model, self.data)
        self.generator = np.random.default_rng(seed)
        self.pending_readings = []

    # %% judging

    def judge_success(self, *, earlier_position: np.ndarray) -> bool:
        """
        Reads only raw state and contacts: the can's centre lies inside its own
        compartment of the second bin below the rim, it rests there without touching the
        robot, and it has not moved a centimetre since the hand left it.

        :param earlier_position: The can's true centre half a second ago.
        :return: Whether the task is done.
        """
        position = self.true_position(label="Can")
        inside = (
            0.105 < position[0] < 0.295
            and 0.285 < position[1] < 0.525
            and 0.80 < position[2] < 0.90
        )
        body = self.model.body("Can_main")
        still = np.linalg.norm(position - earlier_position) < 0.01
        touched = {
            self.model.body(self.model.geom_bodyid[other]).name
            for contact in self.data.contact[: self.data.ncon]
            for geometry, other in (contact.geom, contact.geom[::-1])
            if self.model.geom_bodyid[geometry] == body.id
        }
        free = not any(name.startswith(("gripper", "robot")) for name in touched)
        return bool(inside and still and free and "bin2" in touched)
