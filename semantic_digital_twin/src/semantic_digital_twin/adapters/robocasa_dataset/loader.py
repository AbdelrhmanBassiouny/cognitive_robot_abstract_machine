"""
Loads objects, kitchen appliances, whole kitchen scenes and manipulation tasks from the
RoboCasa dataset into a world.
"""

from __future__ import annotations

import copy
import logging
from dataclasses import dataclass, field
from pathlib import Path
from xml.etree import ElementTree as ET

import mujoco
from typing_extensions import TYPE_CHECKING, Any, ClassVar

if TYPE_CHECKING:
    import numpy
    from robocasa.models.scenes.scene_registry import LayoutType, StyleType

from semantic_digital_twin.adapters.mjcf import MJCFParser
from semantic_digital_twin.adapters.multi_sim import GeomVisibilityAndCollisionType
from semantic_digital_twin.adapters.robocasa_dataset.exceptions import (
    RoboCasaApplianceNotFoundError,
    RoboCasaObjectAssetsNotFoundError,
    RoboCasaObjectHasNoCollisionError,
    RoboCasaObjectInstanceIndexError,
    RoboCasaTaskNotFoundError,
)
from semantic_digital_twin.adapters.robocasa_dataset.sampled_objects import (
    counter_regions_in_a_fixed_order,
)
from semantic_digital_twin.adapters.robocasa_dataset.semantics import (
    RoboCasaKitchenApplianceCategory,
    RoboCasaKitchenApplianceResolver,
    RoboCasaObjectCategory,
    RoboCasaObjectResolver,
    RoboCasaPartCategory,
)
from semantic_digital_twin.exceptions import WorldEntityNotFoundError
from semantic_digital_twin.part_finding.relationships import PartRelationshipInspector
from semantic_digital_twin.pipeline.pipeline import Pipeline
from semantic_digital_twin.semantic_annotations.semantic_annotations import (
    KnobWithHandle,
    MixerLever,
    Sink,
)
from semantic_digital_twin.semantic_annotations.mixins import HasMovableJoint
from semantic_digital_twin.semantic_annotations.part_whole.relationship import (
    HasParts,
)
from semantic_digital_twin.semantic_annotations.natural_language import (
    NaturalLanguageWithTypeDescription,
)
from krrood_spatial_math.spatial_types import (
    HomogeneousTransformationMatrix3Dimensional,
)
from semantic_digital_twin.utils import camel_case_split
from semantic_digital_twin.world import World
from semantic_digital_twin.world_description.connections import (
    ActiveConnection1DOF,
    ScrewAxisConnection,
)
from semantic_digital_twin.world_description.degree_of_freedom import LimitSide
from semantic_digital_twin.world_description.world_entity import (
    Body,
    SemanticAnnotation,
)

logger = logging.getLogger(__name__)

try:
    import robosuite
    import yaml
    from semantic_digital_twin.adapters.robocasa_dataset.mujoco_compat import (
        robocasa_version_assertions_relaxed,
    )

    with robocasa_version_assertions_relaxed():
        from robocasa.environments.kitchen.kitchen import Kitchen
        from robocasa.models.objects.kitchen_objects import OBJ_CATEGORIES
        from robocasa.models.objects.objects import MJCFObject
        from robocasa.models.scenes.kitchen_arena import KitchenArena
        from robocasa.models.scenes import scene_builder, scene_registry
    from robosuite.environments.base import REGISTERED_ENVS
    from robosuite.models.tasks import ManipulationTask
except ImportError:
    logger.warning(
        "robocasa/robosuite are required for RoboCasa dataset loading. Install robosuite from git "
        "('pip install git+https://github.com/ARISE-Initiative/robosuite.git') and then robocasa "
        "('pip install -e .' from a clone of https://github.com/robocasa/robocasa), then run "
        "'python -m robocasa.scripts.download_kitchen_assets' to fetch the fixture/object assets."
    )


@dataclass(kw_only=True)
class RoboCasaTask:
    """
    A RoboCasa manipulation task bound to the
    :class:`~semantic_digital_twin.world.World` it is defined over.

    RoboCasa expresses a task as an environment class that, on top of a kitchen scene, places the
    objects to manipulate, describes the activity in natural language, and positions the robot. This
    wrapper carries the parsed world together with those task-level facts, so a task and the scene it
    plays out in can be passed around as a single value.

    .. note::
        RoboCasa's robot is only used to compose the scene and is not represented here: the robot is
        owned by ``semantic_digital_twin`` and is expected to be spawned separately at
        :attr:`robot_base_pose`.
    """

    world: World
    """
    The kitchen scene the task is defined over, with semantic annotations attached to
    its appliances and manipulated objects.
    """

    instruction: str
    """
    The natural-language description of the task (for example ``"Press the start button
    on the microwave."``).
    """

    manipulated_objects: list[Body]
    """
    The bodies in :attr:`world` that the task requires the robot to interact with.
    """

    robot_base_pose: HomogeneousTransformationMatrix3Dimensional
    """
    The pose, relative to the world root, at which RoboCasa intends the robot to start,
    for spawning the ``semantic_digital_twin``-owned robot.
    """

    referenced_fixtures: dict[str, Body] = field(default_factory=dict)
    """
    The fixtures the task refers to, such as the drawer to open or the sink to place
    into, as their bodies in :attr:`world`, by the name the task refers to them by.
    """


def _mjcf_document_from_element_copy(element: ET.Element) -> str:
    """
    Wrap a copy of a single MJCF XML element (for example one kitchen appliance's
    geometry) into a minimal standalone MJCF document so it can be parsed on its own. A
    copy is used so the original element is not reparented out of whatever tree RoboCasa
    still holds it in.

    :param element: The XML element to wrap, typically a RoboCasa fixture's underlying
        body element.
    :return: The MJCF document as a string.
    """
    root = ET.Element("mujoco")
    worldbody = ET.SubElement(root, "worldbody")
    worldbody.append(copy.deepcopy(element))
    return ET.tostring(root, encoding="unicode")


def _mjcf_document_from_robocasa_object(robocasa_object: MJCFObject) -> str:
    """
    Wrap a RoboCasa object, free to move and scaled as RoboCasa places it in a kitchen,
    into a standalone MJCF document.

    :param robocasa_object: The object, as RoboCasa builds it from its model file.
    :return: The MJCF document as a string.
    """
    root = ET.Element("mujoco")
    root.append(copy.deepcopy(robocasa_object.asset))
    worldbody = ET.SubElement(root, "worldbody")
    worldbody.append(copy.deepcopy(robocasa_object.get_obj()))
    return ET.tostring(root, encoding="unicode")


def _parse_robosuite_mjcf(parser: MJCFParser) -> World:
    """
    Relabels a robosuite/RoboCasa-composed MJCF parser's collision-only geoms, then
    parses it.

    Robosuite's own convention (its ``robosuite.utils.mjcf_utils.sort_elements``) treats a geom
    with an unset or ``0``-valued ``group`` as collision-only ("contact_geoms"), reserving
    ``group 1`` for visual geoms ("visual_geoms") - the opposite of this project's own MJCF
    convention, where :attr:`~GeomVisibilityAndCollisionType.VISIBLE_AND_COLLIDABLE_1` (group 0)
    is visible. MuJoCo compiles an omitted ``group`` attribute to 0 either way, so the two
    conventions are indistinguishable by group number alone once parsed: RoboCasa's own
    collision-decomposition proxy geoms (arbitrary debug colors, never meant to be rendered)
    must be relabelled to this project's :attr:`~GeomVisibilityAndCollisionType.ONLY_COLLIDABLE`
    group before the shared, convention-agnostic :class:`MJCFParser` sees them, or they would be
    parsed as visible and rendered on top of the real materials.

    RoboCasa also marks the regions it places objects by, such as an object's bounding box,
    with fully transparent geoms in the visual group. They are not part of how anything
    looks, so they are relabelled to the invisible
    :attr:`~GeomVisibilityAndCollisionType.UNDEFINED_1` group.

    Some RoboCasa objects, such as its pans, nest their shapes in more than one unnamed body;
    each unnamed body is named after its place among the document's bodies, so that no two
    bodies share a name.

    :param parser: The parser, already constructed from a robosuite/RoboCasa-composed MJCF
        document, to relabel and parse.
    :return: The parsed world.
    """
    for index, body in enumerate(parser.spec.bodies):
        if not body.name:
            body.name = f"unnamed_body_{index}"
        for geom in body.geoms:
            if geom.group == GeomVisibilityAndCollisionType.VISIBLE_AND_COLLIDABLE_1:
                geom.group = GeomVisibilityAndCollisionType.ONLY_COLLIDABLE
            elif geom.rgba[3] == 0 and not geom.material:
                geom.group = GeomVisibilityAndCollisionType.UNDEFINED_1
    return parser.create_world()


def _category_from_class_name(class_name: str) -> str:
    """
    Convert a RoboCasa ``Fixture`` subclass name (upper camel case, for example
    ``"HingeCabinet"``) into a lower snake case category string (for example
    ``"hinge_cabinet"``) suitable for :meth:`~semantic_digital_twin.adapters.robocasa_da
    taset.semantics.RoboCasaCategoryResolver.resolve`.

    :param class_name: The RoboCasa ``Fixture`` subclass name.
    :return: The lower snake case category string.
    """
    return "_".join(token.lower() for token in camel_case_split(class_name))


@dataclass(kw_only=True)
class RoboCasaDatasetLoader:
    """
    Loader for objects, kitchen appliances, and full kitchen scenes from the RoboCasa dataset
    (https://github.com/robocasa/robocasa).

    RoboCasa composes its assets with robosuite/MuJoCo. This loader drives RoboCasa's own Python
    composition code to build the MJCF for a requested kitchen appliance or kitchen, and parses the
    resulting MJCF with the existing :class:`~semantic_digital_twin.adapters.mjcf.MJCFParser`.

    For this to work, ``robocasa`` and ``robosuite`` (installed from git) must be available, and the
    RoboCasa fixture/object assets must be downloaded via
    ``python -m robocasa.scripts.download_kitchen_assets``.

    .. note::
        RoboCasa does not version its internal Python module layout as a stable public API. The import
        paths used here match the module layout at the time this loader was written; if they no longer
        match the installed version, adjust the module-level imports at the top of this file
        accordingly.
    """

    directory: Path = field(
        default_factory=lambda: Path.home() / "robocasa-assets",
    )
    """
    The directory where the RoboCasa fixture/object assets were downloaded to via
    ``python -m robocasa.scripts.download_kitchen_assets``.
    """

    kitchen_appliance_annotator: RoboCasaKitchenApplianceResolver = field(
        default_factory=RoboCasaKitchenApplianceResolver
    )
    """
    Resolver mapping RoboCasa fixture category names to SemanticAnnotation subclasses.
    """

    object_annotator: RoboCasaObjectResolver = field(
        default_factory=RoboCasaObjectResolver
    )
    """
    Resolver mapping RoboCasa object category names to SemanticAnnotation subclasses.
    """

    preprocessing: Pipeline = field(default_factory=lambda: Pipeline(steps=[]))
    """
    The steps every loaded world goes through once it is annotated, such as
    :class:`~semantic_digital_twin.pipeline.part_finding.UseDecomposedObjects`, which
    gives the objects the parts stored for their shapes.
    """

    self_contained_object_groups: ClassVar[tuple[str, ...]] = (
        "objaverse",
        "lightwheel",
    )
    """
    RoboCasa object asset groups (subdirectories of ``objects``) whose ``model.xml``
    files reference their textures and meshes by relative paths and can therefore be
    parsed on any machine.

    The
    ``aigen_objs`` group is deliberately excluded: in the published assets its models reference
    textures by absolute paths from the dataset author's machine, so they fail to load elsewhere.
    """

    scene_composition_robot: ClassVar[str] = "PandaOmron"
    """
    The RoboCasa robot used to compose a task scene.

    RoboCasa requires a robot to build a task, but it is stripped from the resulting
    world because ``semantic_digital_twin`` owns the robot.
    """

    robot_body_name_prefixes: ClassVar[tuple[str, ...]] = (
        "robot",
        "mobilebase",
        "gripper",
        "mount",
    )
    """
    Prefixes of the MJCF body names RoboCasa/robosuite give to the robot and its mounts,
    used to remove the robot from a composed task scene.
    """

    robot_referencing_mjcf_sections: ClassVar[tuple[str, ...]] = (
        "actuator",
        "sensor",
        "tendon",
        "equality",
        "contact",
        "keyframe",
    )
    """
    Top-level MJCF sections that reference the robot's joints or bodies and must be
    removed together with the robot so the remaining document parses without dangling
    references.
    """

    def load_kitchen(
        self,
        *,
        layout_id: LayoutType,
        style_id: StyleType,
        random_number_generator: numpy.random.Generator | None = None,
    ) -> World:
        """
        Compose a full RoboCasa kitchen scene and parse it into a World.

        :param layout_id: A member of ``robocasa.models.scenes.scene_registry.LayoutType``.
        :param style_id: A member of ``robocasa.models.scenes.scene_registry.StyleType``.
        :param random_number_generator: The random number generator used for the (deterministic,
            non-physical) fixture placement within the layout. Defaults to RoboCasa's own default
            generator.
        :return: The composed world, with a SemanticAnnotation attached to each appliance's root body.
        """
        with open(scene_registry.get_layout_path(layout_id)) as layout_file:
            layout_config = yaml.safe_load(layout_file)
        with open(scene_registry.get_style_path(style_id)) as style_file:
            style_config = yaml.safe_load(style_file)

        arena = KitchenArena(
            layout_id=layout_id, style_id=style_id, rng=random_number_generator
        )
        kitchen_appliances = scene_builder.create_fixtures(
            layout_config, style_config, rng=random_number_generator
        )

        task = ManipulationTask(
            mujoco_arena=arena,
            mujoco_robots=[],
            mujoco_objects=list(kitchen_appliances.values()),
        )

        world = _parse_robosuite_mjcf(
            MJCFParser.from_xml_string(
                xml_string=self._weighed_as_composed(task.get_xml())
            )
        )
        self._apply_kitchen_appliance_semantics(
            world=world, kitchen_appliances=kitchen_appliances
        )
        return self.preprocessing.apply(world=world)

    def load_task(
        self,
        *,
        task_name: str,
        layout_id: LayoutType,
        style_id: StyleType,
        seed: int | None = None,
        fixture_updates: dict[str, dict[str, Any]] | None = None,
        task_parameters: dict[str, Any] | None = None,
    ) -> RoboCasaTask:
        """
        Compose a RoboCasa task scene and return it bound to its parsed World.

        The robot RoboCasa composes the scene with is left out of the world, since
        ``semantic_digital_twin`` owns the robot; its start pose is kept on the task.

        :param task_name: The name of a registered RoboCasa kitchen task environment (for example
            ``"TurnOnMicrowave"``).
        :param layout_id: A member of ``robocasa.models.scenes.scene_registry.LayoutType``.
        :param style_id: A member of ``robocasa.models.scenes.scene_registry.StyleType``.
        :param seed: The seed RoboCasa samples the task's objects and their placement
            with; ``None`` samples a different scene on every load.
        :param fixture_updates: Changes to the layout's fixtures, by fixture name: the
            entries of each replace those the layout file gives that fixture.
        :param task_parameters: Arguments of the RoboCasa task itself, by name, for
            example the object categories it samples from.
        :return: The task bound to the world it is defined over.
        :raises RoboCasaTaskNotFoundError: if ``task_name`` is not a registered RoboCasa kitchen
            task.
        """
        environment = self.build_task_environment(
            task_name=task_name,
            layout_id=layout_id,
            style_id=style_id,
            seed=seed,
            fixture_updates=fixture_updates,
            task_parameters=task_parameters,
        )
        return self.load_task_from_environment(environment=environment)

    def build_task_environment(
        self,
        *,
        task_name: str,
        layout_id: LayoutType,
        style_id: StyleType,
        seed: int | None = None,
        fixture_updates: dict[str, dict[str, Any]] | None = None,
        task_parameters: dict[str, Any] | None = None,
    ) -> Any:
        """
        Build and reset the RoboCasa/robosuite environment a task's scene is composed
        in, without parsing it into a World yet, so that what the task's world does not
        hold, such as a placement sampler's region, can be read from the same scene.

        :param task_name: The name of a registered RoboCasa kitchen task environment
            (for example ``"TurnOnMicrowave"``).
        :param layout_id: A member of ``robocasa.models.scenes.scene_registry.LayoutType``.
        :param style_id: A member of ``robocasa.models.scenes.scene_registry.StyleType``.
        :param seed: The seed RoboCasa samples the task's objects and their placement
            with; ``None`` samples a different scene on every build.
        :param fixture_updates: Changes to the layout's fixtures, by fixture name: the
            entries of each replace those the layout file gives that fixture.
        :param task_parameters: Arguments of the RoboCasa task itself, by name, for
            example the object categories it samples from.
        :return: The reset environment.
        :raises RoboCasaTaskNotFoundError: if ``task_name`` is not a registered RoboCasa kitchen
            task.
        """
        if task_name not in self._available_task_names():
            raise RoboCasaTaskNotFoundError(
                task_name=task_name, available_task_names=self._available_task_names()
            )

        with counter_regions_in_a_fixed_order():
            environment = robosuite.make(
                env_name=task_name,
                robots=self.scene_composition_robot,
                layout_ids=int(layout_id),
                style_ids=int(style_id),
                update_fxtr_cfg_dict=fixture_updates,
                has_renderer=False,
                has_offscreen_renderer=False,
                use_camera_obs=False,
                control_freq=20,
                ignore_done=True,
                seed=seed,
                **(task_parameters or {}),
            )
            environment.reset()
        return environment

    def load_task_from_environment(self, *, environment: Any) -> RoboCasaTask:
        """
        Parse an already built and reset task environment into a
        :class:`RoboCasaTask`.

        :param environment: A reset RoboCasa/robosuite task environment, typically
            obtained from :meth:`build_task_environment`.
        :return: The task bound to the world it is defined over.
        """
        episode_metadata = environment.get_ep_meta()
        object_world_poses = self._object_world_poses(environment=environment)
        stripped_document = self._strip_robot_and_bake_object_poses(
            mjcf_document=environment.sim.model.get_xml(),
            object_world_poses=object_world_poses,
        )

        document = ET.fromstring(stripped_document)
        # robosuite wraps MuJoCo's model; the bake reads MuJoCo's own
        self._bake_inertials(document, environment.sim.model._model)
        self._give_every_joint_a_body_of_its_own(document)
        mirrored_joints = self._mirror_joints_opening_towards_negative(document)
        world = _parse_robosuite_mjcf(
            MJCFParser.from_xml_string(
                xml_string=ET.tostring(document, encoding="unicode")
            )
        )
        self._apply_joint_positions(
            world=world, environment=environment, mirrored_joints=mirrored_joints
        )
        self._apply_kitchen_appliance_semantics(
            world=world, kitchen_appliances=environment.fixtures
        )
        self._annotate_mixer_levers(world, mirrored_joints)
        manipulated_objects = self._apply_task_object_semantics(
            world=world,
            object_configurations=environment.object_cfgs,
            objects=environment.objects,
        )
        world = self.preprocessing.apply(world=world)

        return RoboCasaTask(
            world=world,
            instruction=episode_metadata["lang"],
            manipulated_objects=manipulated_objects,
            robot_base_pose=HomogeneousTransformationMatrix3Dimensional.from_xyz_rpy(
                x=episode_metadata["init_robot_base_pos"][0],
                y=episode_metadata["init_robot_base_pos"][1],
                z=episode_metadata["init_robot_base_pos"][2],
                roll=episode_metadata["init_robot_base_ori"][0],
                pitch=episode_metadata["init_robot_base_ori"][1],
                yaw=episode_metadata["init_robot_base_ori"][2],
            ),
            referenced_fixtures=self._find_referenced_fixtures(
                world=world, environment=environment
            ),
        )

    def _find_referenced_fixtures(
        self, *, world: World, environment: Any
    ) -> dict[str, Body]:
        """
        :param world: The world the task scene was parsed into.
        :param environment: The reset environment the scene was composed in.
        :return: The bodies of the fixtures the task refers to, by the name it refers
            to them by. A reference RoboCasa gives with further data holds its fixture
            first.
        """
        bodies = {}
        for reference, value in environment.fixture_refs.items():
            fixture = value[0] if isinstance(value, tuple) else value
            body = self._find_body(world=world, name=fixture.name)
            if body is not None:
                bodies[reference] = body
        return bodies

    @staticmethod
    def _mirror_joints_opening_towards_negative(document: ET.Element) -> set[str]:
        """
        Mirror, in place, every joint of an MJCF document whose range runs from a
        negative position up to 0, such as that of a RoboCasa drawer, so that it opens
        towards positive positions instead, as semantic_digital_twin's joints do.

        :param document: The MJCF document of a task scene.
        :return: The names of the mirrored joints.
        """
        mirrored = set()
        for joint in document.iter("joint"):
            joint_range = joint.get("range")
            if joint_range is None:
                continue
            lower, upper = (float(value) for value in joint_range.split())
            if not lower < upper == 0.0:
                continue
            axis = [float(value) for value in joint.get("axis", "0 0 1").split()]
            joint.set("axis", " ".join(str(-value) for value in axis))
            joint.set("range", f"0 {-lower}")
            mirrored.add(joint.get("name"))
        return mirrored

    @staticmethod
    def _apply_joint_positions(
        *, world: World, environment: Any, mirrored_joints: set[str]
    ) -> None:
        """
        Set every joint of ``world`` that the environment's simulation also has to the
        position the simulation holds it at, such as that of a drawer the task opened.

        :param world: The world the task scene was parsed into.
        :param environment: The reset environment the scene was composed in.
        :param mirrored_joints: The names of the joints the world holds mirrored, see
            :meth:`_mirror_joints_opening_towards_negative`.
        """
        model, data = environment.sim.model, environment.sim.data
        joint_ids = {model.joint_id2name(joint): joint for joint in range(model.njnt)}
        for connection in world.connections:
            if not isinstance(connection, ActiveConnection1DOF):
                continue
            joint = joint_ids.get(connection.name.name)
            if joint is None:
                continue
            position = float(data.qpos[model.jnt_qposadr[joint]])
            connection.position = (
                -position if connection.name.name in mirrored_joints else position
            )

    @staticmethod
    def _annotate_mixer_levers(world: World, mirrored_joints: set[str]) -> None:
        """
        Annotate, as a :class:`MixerLever`, the body of every sink's handle that tilts
        on a revolute hinge sitting on a revolute swivel; RoboCasa runs the water
        hottest at the upper end of the swivel's range.

        :param world: The world the task scene was parsed into, its joints each moving a
            body of its own.
        :param mirrored_joints: The names of the joints the world holds mirrored, see
            :meth:`_mirror_joints_opening_towards_negative`.
        """
        for sink in world.get_semantic_annotations_by_type(
            semantic_annotation_type=Sink
        ):
            if sink.handle is None:
                continue
            handle_bodies = [
                sink.handle.root,
                *world.compute_descendent_child_kinematic_structure_entities(
                    kinematic_structure_entity=sink.handle.root
                ),
            ]
            levers = [
                body
                for body in handle_bodies
                if isinstance(body, Body)
                and (
                    isinstance(body.parent_connection, ScrewAxisConnection)
                    and body.parent_connection.behaves_like_a_revolute_connection
                )
                and (
                    isinstance(
                        body.parent_connection.parent.parent_connection,
                        ScrewAxisConnection,
                    )
                    and body.parent_connection.parent.parent_connection.behaves_like_a_revolute_connection
                )
            ]
            if not levers:
                continue
            lever = levers[0]
            swivel = lever.parent_connection.parent.parent_connection
            hot_side = (
                LimitSide.LOWER
                if swivel.name.name in mirrored_joints
                else LimitSide.UPPER
            )
            with world.modify_world():
                world.add_semantic_annotation(
                    semantic_annotation=MixerLever(root=lever, hot_side=hot_side)
                )

    @staticmethod
    def _available_task_names() -> list[str]:
        """
        Return the names of the registered RoboCasa kitchen task environments, in sorted
        order.

        :return: The registered kitchen task names.
        """
        return sorted(
            name
            for name, environment_class in REGISTERED_ENVS.items()
            if isinstance(environment_class, type)
            and issubclass(environment_class, Kitchen)
        )

    @staticmethod
    def _object_world_poses(*, environment: Any) -> dict[str, tuple[Any, Any]]:
        """
        Read the world pose of each manipulated object's root body from the reset
        simulation.

        RoboCasa places manipulated objects by writing their pose into the simulation
        state (they are attached with free joints), so the pose is not present in the
        composed MJCF document and must be read from the simulation and baked back in.

        :param environment: The reset RoboCasa task environment.
        :return: Mapping from each object's root body name to its ``(position,
            orientation)`` world pose, with the orientation as a scalar-first
            quaternion.
        """
        object_world_poses: dict[str, tuple[Any, Any]] = {}
        for robocasa_object in environment.objects.values():
            body_id = environment.sim.model.body_name2id(robocasa_object.root_body)
            object_world_poses[robocasa_object.root_body] = (
                environment.sim.data.body_xpos[body_id].copy(),
                environment.sim.data.body_xquat[body_id].copy(),
            )
        return object_world_poses

    @classmethod
    def _strip_robot_and_bake_object_poses(
        cls, *, mjcf_document: str, object_world_poses: dict[str, tuple[Any, Any]]
    ) -> str:
        """
        Remove the robot from a composed task's MJCF document and write the sampled
        world poses of the manipulated objects into it.

        The robot bodies and the MJCF sections referencing them are removed so the
        document parses without a robot. Each manipulated object body is given the pose
        RoboCasa sampled for it, which the composed document does not carry because
        free-jointed objects are placed via the simulation state.

        :param mjcf_document: The composed task's MJCF document.
        :param object_world_poses: Mapping from object root body name to its sampled
            world pose, as returned by :meth:`_object_world_poses`.
        :return: The robot-free MJCF document with object poses baked in.
        """
        root = ET.fromstring(mjcf_document)
        worldbody = root.find("worldbody")
        for body in list(worldbody.findall("body")):
            body_name = body.get("name") or ""
            if body_name.startswith(cls.robot_body_name_prefixes) or body_name.endswith(
                "_eef_target"
            ):
                worldbody.remove(body)

        for section_tag in cls.robot_referencing_mjcf_sections:
            for section in root.findall(section_tag):
                root.remove(section)

        for body in worldbody.iter("body"):
            pose = object_world_poses.get(body.get("name"))
            if pose is None:
                continue
            position, orientation = pose
            body.set("pos", cls._format_vector(vector=position))
            body.set("quat", cls._format_vector(vector=orientation))

        return ET.tostring(root, encoding="unicode")

    @classmethod
    def _weighed_as_composed(cls, document_text: str) -> str:
        """
        :param document_text: An MJCF document RoboCasa composed, whose geoms still carry
            the densities RoboCasa weighs them by.
        :return: The document with every body that weighs anything given the inertial
            properties MuJoCo derives from those densities, see :meth:`_bake_inertials`.
            A world keeps no densities, so a body parsed without an inertial would be
            weighed at MuJoCo's default density once the world is simulated again.
        """
        document = ET.fromstring(document_text)
        # named as _parse_robosuite_mjcf names them, so the bake finds them by name
        for index, body in enumerate(document.find("worldbody").iter("body"), start=1):
            if not body.get("name"):
                body.set("name", f"unnamed_body_{index}")
        renamed = ET.tostring(document, encoding="unicode")
        cls._bake_inertials(
            document, mujoco.MjModel.from_xml_string(renamed)
        )
        return ET.tostring(document, encoding="unicode")

    @classmethod
    def _bake_inertials(cls, document: ET.Element, model: mujoco.MjModel) -> None:
        """
        Give every body of ``document`` that ``model`` simulates with a mass the
        inertial properties it is simulated with.

        The document RoboCasa's simulation gives back does not say which of a body's
        geoms RoboCasa weighs, so weighed from its geoms alone a drawer would also weigh
        the region marking its inside.

        :param document: An MJCF document, changed in place.
        :param model: The model MuJoCo simulates the document's bodies with.
        """
        simulated = {model.body(index).name: index for index in range(model.nbody)}
        for body in document.find("worldbody").iter("body"):
            index = simulated.get(body.get("name"))
            if index is None or model.body_mass[index] <= 0.0:
                continue
            for inertial in body.findall("inertial"):
                body.remove(inertial)
            inertial = ET.Element(
                "inertial",
                pos=cls._format_vector(vector=model.body_ipos[index]),
                quat=cls._format_vector(vector=model.body_iquat[index]),
                mass=cls._format_vector(vector=[model.body_mass[index]]),
                diaginertia=cls._format_vector(vector=model.body_inertia[index]),
            )
            body.insert(0, inertial)

    @classmethod
    def _give_every_joint_a_body_of_its_own(
        cls, document: ET.Element, wrapper_mass: float = 1e-4
    ) -> None:
        """
        Split, in place, every body of an MJCF document that moves on more than one
        joint into a chain of bodies moving on one joint each, so that every joint
        becomes a connection of the world; a RoboCasa faucet handle, for one, turns on
        one joint to run the water and on another to set its temperature.

        MuJoCo composes the joints of a body in the order they are listed, the first
        nearest the parent, so each joint but the last moves a new body wrapped around
        the rest. The innermost body keeps the original name, the geoms and the
        children; a wrapper is named after the body and its joint, and weighs next to
        nothing.

        :param document: The task's MJCF document, changed in place.
        :param wrapper_mass: The mass given to each new wrapping body.
        """
        parents = {
            child: parent
            for parent in document.find("worldbody").iter()
            for child in parent
        }
        for body in list(document.find("worldbody").iter("body")):
            joints = [
                joint
                for joint in body.findall("joint")
                if joint.get("type", "hinge") != "free"
            ]
            for joint in joints[:-1]:
                parent = parents[body]
                wrapper = ET.Element(
                    "body",
                    name=f"{body.get('name')}_{joint.get('name')}_wrapper",
                )
                for attribute in ("pos", "quat"):
                    if body.get(attribute) is not None:
                        wrapper.set(attribute, body.get(attribute))
                        del body.attrib[attribute]
                wrapper.append(
                    ET.Element(
                        "inertial",
                        pos="0 0 0",
                        mass=cls._format_vector(vector=[wrapper_mass]),
                        diaginertia=cls._format_vector(vector=[wrapper_mass] * 3),
                    )
                )
                body.remove(joint)
                wrapper.append(joint)
                parent.insert(list(parent).index(body), wrapper)
                parent.remove(body)
                wrapper.append(body)
                parents[wrapper] = parent
                parents[body] = wrapper

    @staticmethod
    def _format_vector(*, vector: Any) -> str:
        """
        Format a numeric vector as a space-separated MJCF attribute value.

        :param vector: The numeric vector to format.
        :return: The space-separated string representation.
        """
        return " ".join(f"{component:.10g}" for component in vector)

    def _apply_task_object_semantics(
        self,
        *,
        world: World,
        object_configurations: list[dict[str, Any]],
        objects: dict[str, Any],
    ) -> list[Body]:
        """
        Attach a SemanticAnnotation to each manipulated object's body and collect those
        bodies.

        The object's sampled category drives the annotation, falling back to
        NaturalLanguageWithTypeDescription when the category has no matching
        SemanticAnnotation subclass. The annotation goes to the body with the object's
        shape, see :meth:`_body_with_shape`, while the body RoboCasa moves the object by
        is the one collected. An object whose body is not present in ``world``
        (RoboCasa's object sampling is stochastic per reset) is skipped.

        :param world: The world the task scene was parsed into.
        :param object_configurations: The task's object configurations, as produced by
            RoboCasa's ``env.object_cfgs``.
        :param objects: Mapping from object name to the RoboCasa object instance, as
            produced by RoboCasa's ``env.objects``.
        :return: The annotated manipulated object bodies.
        """
        manipulated_objects: list[Body] = []
        for object_configuration in object_configurations:
            robocasa_object = objects.get(object_configuration["name"])
            if robocasa_object is None:
                continue
            body = self._find_body(world=world, name=robocasa_object.root_body)
            if body is None:
                continue
            self._attach_semantic_annotation(
                world=world,
                body=self._body_with_shape(world, body),
                category=str(object_configuration["info"]["cat"]),
            )
            manipulated_objects.append(body)
        return manipulated_objects

    @staticmethod
    def _body_with_shape(world: World, body: Body) -> Body:
        """
        The body an object's annotation belongs to, the same one it is annotated at when
        loaded alone by :meth:`load_object`.

        Some RoboCasa objects, such as its pans, keep their shape in a body below the
        body RoboCasa moves them by, which in a task may show only the liquid they hold.

        :param world: The world the object was parsed into.
        :param body: The body RoboCasa moves the object by.
        :return: The first body, from ``body`` down, that collides; ``body`` if none
            does.
        """
        for candidate in [
            body,
            *world.compute_descendent_child_kinematic_structure_entities(
                kinematic_structure_entity=body
            ),
        ]:
            if isinstance(candidate, Body) and candidate.has_collision():
                return candidate
        return body

    def load_kitchen_appliance(
        self,
        *,
        category: RoboCasaKitchenApplianceCategory,
        style_id: StyleType | None = None,
    ) -> World:
        """
        Load a single RoboCasa kitchen appliance (for example a cabinet or a microwave)
        as a standalone world.

        The appliance is taken from a composed kitchen so that it carries the size, model, and
        texture configuration RoboCasa authored for it: the first fixture whose category matches
        ``category`` across the available kitchen layouts is used. RoboCasa realises a single
        semantic category with several concrete fixture variants (for example a cabinet as a hinged,
        single, open, panel, or housing cabinet); any of them satisfies the request.

        :param category: The appliance category to load.
        :param style_id: The visual style to compose the source kitchen with. Defaults to RoboCasa's
            first style.
        :return: The loaded world, with a SemanticAnnotation attached to the appliance's root body.
        :raises RoboCasaApplianceNotFoundError: if no layout contains a fixture of ``category``.
        """
        appliance = self._find_configured_appliance(
            category=category, style_id=style_id
        )
        world = _parse_robosuite_mjcf(
            MJCFParser.from_xml_string(
                xml_string=self._weighed_as_composed(appliance.get_xml())
            )
        )
        self._apply_kitchen_appliance_semantics(
            world=world, kitchen_appliances={appliance.name: appliance}
        )
        return self.preprocessing.apply(world=world)

    def _find_configured_appliance(
        self,
        *,
        category: RoboCasaKitchenApplianceCategory,
        style_id: StyleType | None,
    ) -> Any:
        """
        Search the RoboCasa kitchen layouts for the first fully configured fixture whose
        category matches ``category``. Composing a kitchen is what gives each fixture
        the size, model, and texture configuration that standalone fixture construction
        lacks.

        :param category: The appliance category to search for.
        :param style_id: The visual style to compose candidate kitchens with, or None
            for the default.
        :return: The matching RoboCasa fixture instance.
        :raises RoboCasaApplianceNotFoundError: if no layout contains a matching
            fixture.
        """
        target_annotation_class = (
            self.kitchen_appliance_annotator.category_to_annotation_class[category]
        )
        style = (
            style_id if style_id is not None else next(iter(scene_registry.StyleType))
        )
        with open(scene_registry.get_style_path(style)) as style_file:
            style_config = yaml.safe_load(style_file)

        for layout in self._kitchen_layouts():
            with open(scene_registry.get_layout_path(layout)) as layout_file:
                layout_config = yaml.safe_load(layout_file)
            for appliance in scene_builder.create_fixtures(
                layout_config, style_config
            ).values():
                appliance_category = _category_from_class_name(type(appliance).__name__)
                if (
                    self.kitchen_appliance_annotator.resolve(
                        category=appliance_category
                    )
                    is target_annotation_class
                ):
                    return appliance
        raise RoboCasaApplianceNotFoundError(category=category)

    @staticmethod
    def _kitchen_layouts() -> list[LayoutType]:
        """
        Return the concrete RoboCasa kitchen layouts, excluding the aggregate selectors
        (such as ``ALL`` or ``TRAIN``) that do not denote a single kitchen.

        :return: The concrete layouts, in registry order.
        """
        return [
            layout
            for layout in scene_registry.LayoutType
            if layout.name.startswith("LAYOUT")
        ]

    def object_model_files(self, category: RoboCasaObjectCategory) -> list[Path]:
        """
        :param category: The object category, a key of
            ``robocasa.models.objects.kitchen_objects.OBJ_CATEGORIES``.
        :return: The model of every downloaded instance of the category among the
            self-contained groups listed in :attr:`self_contained_object_groups`, in
            the order :meth:`load_object` indexes them.
        """
        objects_directory = self.directory / "objects"
        return sorted(
            model_file
            for group in self.self_contained_object_groups
            for model_file in (objects_directory / group).glob(
                f"{category}/**/model.xml"
            )
        )

    def load_object(
        self, *, category: RoboCasaObjectCategory, instance_index: int = 0
    ) -> World:
        """
        Load a single RoboCasa object as a standalone world.

        :param category: The object category, a key of
            ``robocasa.models.objects.kitchen_objects.OBJ_CATEGORIES``. RoboCasa groups its object
            assets by source (for example ``objaverse``); only the self-contained groups listed in
            :attr:`self_contained_object_groups` are searched.
        :param instance_index: Which of the category's downloaded asset instances to load.
        :return: The loaded world, with a SemanticAnnotation attached to the object's root body.
        """
        objects_directory = self.directory / "objects"
        model_files = self.object_model_files(category)
        if not model_files:
            raise RoboCasaObjectAssetsNotFoundError(
                category=category,
                searched_object_groups=self.self_contained_object_groups,
                objects_directory=objects_directory,
            )
        if instance_index >= len(model_files):
            raise RoboCasaObjectInstanceIndexError(
                category=category,
                requested_instance_index=instance_index,
                available_instance_count=len(model_files),
                searched_object_groups=self.self_contained_object_groups,
                objects_directory=objects_directory,
            )

        model_file = model_files[instance_index]
        group = model_file.relative_to(objects_directory).parts[0]
        robocasa_object = MJCFObject(
            name=category,
            mjcf_path=str(model_file),
            scale=OBJ_CATEGORIES[category][group].scale,
        )
        world = _parse_robosuite_mjcf(
            MJCFParser.from_xml_string(
                xml_string=self._weighed_as_composed(
                    _mjcf_document_from_robocasa_object(robocasa_object)
                )
            )
        )
        self._apply_object_semantics(world=world, category=category)
        return self.preprocessing.apply(world=world)

    def _apply_kitchen_appliance_semantics(
        self, *, world: World, kitchen_appliances: dict[str, Any]
    ) -> None:
        """
        Attach a SemanticAnnotation to the root body of each kitchen appliance, using
        the appliance annotator where the appliance's category matches a known
        SemanticAnnotation subclass, and falling back to
        NaturalLanguageWithTypeDescription otherwise.

        :param world: The world the appliances were parsed into.
        :param kitchen_appliances: Mapping from appliance name to the RoboCasa
            ``Fixture`` instance it was built from.
        """
        for appliance_name, kitchen_appliance in kitchen_appliances.items():
            body = self._find_body(world=world, name=appliance_name)
            if body is None:
                continue
            category = _category_from_class_name(type(kitchen_appliance).__name__)
            self._attach_semantic_annotation(world=world, body=body, category=category)

    def _apply_object_semantics(
        self, *, world: World, category: RoboCasaObjectCategory
    ) -> None:
        """
        Attach a SemanticAnnotation to the root body of a loaded object.

        The object's own body is the first body in the world with collision geometry:
        :meth:`~semantic_digital_twin.adapters.mjcf.MJCFParser.create_world` always creates an empty placeholder root body named after the
        MJCF worldbody, distinct from the loaded content.

        :param world: The world the object was parsed into.
        :param category: The RoboCasa object category the object belongs to.
        """
        bodies_with_collision = world.bodies_with_collision
        if not bodies_with_collision:
            raise RoboCasaObjectHasNoCollisionError(category=category)
        self._attach_semantic_annotation(
            world=world, body=bodies_with_collision[0], category=category
        )

    def _attach_semantic_annotation(
        self, *, world: World, body: Body, category: str
    ) -> None:
        """
        Attach the SemanticAnnotation matching ``category`` to ``body``, falling back to
        NaturalLanguageWithTypeDescription if no matching SemanticAnnotation subclass is
        known, and attaching the annotations of the parts found under ``body``.

        :param world: The world ``body`` belongs to.
        :param body: The body to annotate.
        :param category: The RoboCasa appliance or object category of ``body``.
        """
        annotation_class = self.kitchen_appliance_annotator.resolve(
            category=category
        ) or self.object_annotator.resolve(category=category)

        if annotation_class is not None and issubclass(
            annotation_class, HasMovableJoint
        ):
            body = self._moving_part_of(world, body)
        with world.modify_world():
            if annotation_class is not None:
                annotation = annotation_class(root=body)
            else:
                annotation = NaturalLanguageWithTypeDescription(
                    root=body, description=category, type_description=category
                )
            world.add_semantic_annotation(semantic_annotation=annotation)
            self._attach_sub_part_annotations(
                world=world, parent_annotation=annotation, parent_body=body
            )

    @staticmethod
    def _moving_part_of(world: World, fixture_root: Body) -> Body:
        """
        :param world: The world the fixture belongs to.
        :param fixture_root: The root body of a fixture, such as a drawer's housing.
        :return: The fixture's part that moves, such as the drawer that slides out of
            its housing: a body below ``fixture_root`` hanging from a joint of one
            degree of freedom, or ``fixture_root`` itself if none does.
        """
        descendants = world.compute_descendent_child_kinematic_structure_entities(
            kinematic_structure_entity=fixture_root
        )
        return next(
            (
                body
                for body in descendants
                if isinstance(body, Body)
                and isinstance(body.parent_connection, ActiveConnection1DOF)
            ),
            fixture_root,
        )

    def _attach_sub_part_annotations(
        self, *, world: World, parent_annotation: SemanticAnnotation, parent_body: Body
    ) -> None:
        """
        Annotate the bodies below ``parent_body`` that RoboCasa ships as parts of a
        fixture, such as handles, doors, drawers, knobs, buttons, levers and faucets,
        and attach each as a part of the nearest enclosing annotation that has room for
        it.

        A part is recognized by the word its body name contains (see
        :class:`~semantic_digital_twin.adapters.robocasa_dataset.semantics.RoboCasaPartCategory`).
        Parts nested in a part, such as a handle on a door, attach to that part. A part
        keeps the joint it moves on.

        :param world: The world ``parent_body`` belongs to.
        :param parent_annotation: The annotation that parts found among the direct children
            of ``parent_body`` are attached to.
        :param parent_body: The body whose direct children are searched for parts.
        """
        for child_body in parent_body.child_kinematic_structure_entities:
            if not isinstance(child_body, Body):
                continue
            child_annotation = self._attach_part_annotation(
                world, parent_annotation, child_body
            )
            self._attach_sub_part_annotations(
                world=world,
                parent_annotation=child_annotation or parent_annotation,
                parent_body=child_body,
            )

    @staticmethod
    def _attach_part_annotation(
        world: World, whole: SemanticAnnotation, body: Body
    ) -> SemanticAnnotation | None:
        """
        Annotate ``body`` with the first part category its name contains that ``whole``
        has room for, and attach it as a part of ``whole``.

        :param world: The world ``body`` belongs to.
        :param whole: The annotation to attach the part to.
        :param body: The body to annotate.
        :return: The annotation of the part, or None if ``whole`` has no room for a part
            the name of ``body`` contains.
        """
        if not isinstance(whole, HasParts):
            return None
        part_types_with_room = [
            relationship.part_type
            for relationship in PartRelationshipInspector.all_of_type(
                whole_type=type(whole)
            )
            if relationship.holds_many or not relationship.is_filled_in(whole=whole)
        ]
        for part_category in RoboCasaPartCategory.all_named_in(body.name.name):
            if not any(
                issubclass(part_category.annotation_class, part_type)
                for part_type in part_types_with_room
            ):
                continue
            part = None
            if part_category is RoboCasaPartCategory.KNOB:
                part = KnobWithHandle.split_from(body)
            if part is None:
                part = part_category.annotation_class(root=body)
            world.add_semantic_annotation(semantic_annotation=part)
            whole.add(part=part)
            return part
        return None

    @staticmethod
    def _find_body(*, world: World, name: str) -> Body | None:
        """
        Look up a body by name, returning None instead of raising if it is not present.

        Falls back to the first body whose name starts with ``name`` if no exact match
        exists, since robosuite may rename a merged object's root body (for example to
        ``f"{name}_main"``).

        :param world: The world to search.
        :param name: The name of the body to look up.
        :return: The body, or None if no matching body exists in the world.
        """
        try:
            return world.get_body_by_name(name=name)
        except WorldEntityNotFoundError:
            pass

        matching_bodies = [
            body for body in world.bodies if body.name.name.startswith(name)
        ]
        return matching_bodies[0] if matching_bodies else None
