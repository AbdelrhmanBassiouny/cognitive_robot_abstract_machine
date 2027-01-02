"""
What can go wrong while the robots perform RoboCasa's atomic tasks.
"""

from __future__ import annotations

from abc import ABC
from dataclasses import dataclass

from coraplex.plans.failures import PlanFailure
from krrood.exceptions import DataclassException
from krrood_spatial_math.spatial_types import Pose3Dimensional
from semantic_digital_twin.semantic_annotations.semantic_annotations import Door
from semantic_digital_twin.world_description.connections import ActiveConnection1DOF
from semantic_digital_twin.world_description.world_entity import Body

# %% placing


@dataclass
class NoPlacementSpot(DataclassException):
    """
    Raised when an object is to be put down but no spot is found that it fits on.
    """

    body: Body
    """
    The object to be put down.
    """

    def error_message(self) -> str:
        return f"No spot was found to put {self.body.name} down on."

    def suggest_correction(self) -> str:
        return "Clear the place it is to go to, or compose another episode."


# %% picking up


@dataclass
class ObjectNotPickedUp(DataclassException):
    """
    Raised when every pick-up of an object in a physical simulation left it behind.
    """

    body: Body
    """
    The object to be picked up.
    """

    def error_message(self) -> str:
        return f"The gripper did not hold {self.body.name} after picking it up."

    def suggest_correction(self) -> str:
        return "Try other grasps, or a firmer grip."


# %% fixtures


@dataclass
class JointNotPushedToItsEnd(DataclassException):
    """
    Raised when every push of a part left the joint it hangs from short of the end of
    its travel.
    """

    joint_name: str
    """
    The name RoboCasa gives the joint.
    """

    position: float
    """
    Where the joint stands after the last push.
    """

    end: float
    """
    The end of its travel it was pushed towards.
    """

    def error_message(self) -> str:
        return (
            f"{self.joint_name} stands at {self.position:.4f}, not at {self.end:.4f}."
        )

    def suggest_correction(self) -> str:
        return "Push the part from other sides, or check what holds it back."


@dataclass
class RackNotLeftIn(PlanFailure):
    """
    Raised when the hand has left the oven's rack for the last time and the rack is not
    fully in.
    """

    distance: float
    """
    How far the rack stands from fully in, in metres.
    """

    pushes: int
    """
    How often the rack was pushed in.
    """

    def error_message(self) -> str:
        return f"The rack stands {self.distance:.3f} m out after {self.pushes} pushes."

    def suggest_correction(self) -> str:
        return "Push from another stand, or check whether the hand still holds the bar."


@dataclass
class NoRackAtLevel(DataclassException):
    """
    Raised when an oven has neither a rack nor a tray at the level asked for, nor at the
    bottom.
    """

    fixture_name: str
    """
    The name RoboCasa gives the oven.
    """

    level: int
    """
    The level asked for, 0 at the bottom.
    """

    def error_message(self) -> str:
        return f"{self.fixture_name} has no rack or tray at level {self.level}."

    def suggest_correction(self) -> str:
        return "Ask for a level the oven has a rack or a tray at."


# %% driving


@dataclass
class NoPathThroughTheKitchen(DataclassException):
    """
    Raised when the free space of the kitchen's floor connects no spot near where the
    robot stands with one near where it is to stand, however little clearance it keeps.
    """

    smallest_clearance: float
    """
    The least clearance from the kitchen, in metres, a path was searched for with.
    """

    def error_message(self) -> str:
        return (
            f"No path through the kitchen's free space keeps "
            f"{self.smallest_clearance:.2f} m clear of the kitchen."
        )

    def suggest_correction(self) -> str:
        return "Compose another episode, or let the robot keep less clearance."


# %% stored runs


@dataclass
class NoStoredRun(DataclassException):
    """
    Raised when a run of a task is to be replayed but none is stored.
    """

    task: str
    """
    The name of the task.
    """

    def error_message(self) -> str:
        return f"No run of {self.task} is stored."

    def suggest_correction(self) -> str:
        return "Run the task with physics and a database to store its run in first."


@dataclass(kw_only=True)
class UnknownStoredRunIdentifier(DataclassException):
    """
    Raised when a run is to be read back by an identifier no stored run has.
    """

    identifier: str
    """
    The identifier asked for.
    """

    def error_message(self) -> str:
        return f"No stored run has the identifier {self.identifier}."

    def suggest_correction(self) -> str:
        return "List the stored runs and take the identifier of one of them."


@dataclass
class DegreesOfFreedomNotInTheWorld(DataclassException):
    """
    Raised when a stored run is to be replayed in a world that lacks degrees of freedom
    the run moved.
    """

    names: list[str]
    """
    The names of the degrees of freedom the world lacks.
    """

    def error_message(self) -> str:
        return f"The world has no degrees of freedom named {', '.join(self.names)}."

    def suggest_correction(self) -> str:
        return (
            "Compose the episode with the layout, style, seed and robot the run was "
            "recorded with."
        )


# %% actions at the sink


@dataclass
class PreconditionsNotMet(PlanFailure):
    """
    Raised when an action starts in a world its preconditions do not hold in.
    """

    action_name: str
    """
    The name of the action.
    """

    false_preconditions: list[str]
    """
    The preconditions that do not hold, in words.
    """

    def error_message(self) -> str:
        return (
            f"{self.action_name} cannot start: {'; '.join(self.false_preconditions)}."
        )

    def suggest_correction(self) -> str:
        return "Bring the world into a state these hold in first, by another action."


@dataclass
class FaucetHandleStoppedShort(PlanFailure, ABC):
    """
    Raised when a push left the faucet's handle short of where it was to be pushed.
    """

    lift_joint: ActiveConnection1DOF
    """
    The joint the handle is lifted about.
    """

    position: float
    """
    Where the handle stands after the push, in radians.
    """

    goal: float
    """
    Where the handle was to be pushed to, in radians.
    """

    def error_message(self) -> str:
        return (
            f"{self.lift_joint.name} stands at {self.position:.3f} rad after the push, "
            f"short of {self.goal:.3f} rad."
        )

    def suggest_correction(self) -> str:
        return "Push further, or put the finger closer to the handle."


@dataclass
class FaucetNotTurnedOn(FaucetHandleStoppedShort):
    """
    Raised when a push left the faucet's handle short of where the water runs.
    """


@dataclass
class FaucetNotTurnedOff(FaucetHandleStoppedShort):
    """
    Raised when a push left the faucet's handle above where the water stops.
    """


@dataclass
class HandleHasNoBar(DataclassException):
    """
    Raised when a faucet's handle has no cylinder in its collision to push as its bar.
    """

    handle: Body
    """
    The handle.
    """

    def error_message(self) -> str:
        return f"{self.handle.name} has no cylinder in its collision."

    def suggest_correction(self) -> str:
        return "Push a lever handle, whose bar is a cylinder."


@dataclass
class LeverSwungAside(PlanFailure):
    """
    Raised when turning the faucet on swung its handle about another of its joints, such
    as the one choosing the water's temperature.
    """

    joint: ActiveConnection1DOF
    """
    The joint the handle was swung about.
    """

    change: float
    """
    How far the handle was swung about it, in radians.
    """

    tolerance: float
    """
    How far it may be swung, in radians.
    """

    def error_message(self) -> str:
        return (
            f"{self.joint.name} moved by {self.change:.3f} rad, more than "
            f"{self.tolerance:.3f} rad."
        )

    def suggest_correction(self) -> str:
        return "Bring the finger in beside the handle rather than against it."


@dataclass
class LeverNotSwungFarEnough(PlanFailure):
    """
    Raised when swinging a faucet's lever about its temperature joint left it short of
    the position it was swung towards.
    """

    temperature_joint: ActiveConnection1DOF
    """
    The joint the lever is swung about to choose the water's temperature.
    """

    position: float
    """
    Where the lever stands after the swing, in radians.
    """

    goal: float
    """
    Where the lever was to be swung to, in radians.
    """

    def error_message(self) -> str:
        return (
            f"{self.temperature_joint.name} stands at {self.position:.3f} rad after "
            f"the swing, short of {self.goal:.3f} rad."
        )

    def suggest_correction(self) -> str:
        return "Swing further, or bring the finger closer to the lever."


@dataclass
class SpoutHasNoBar(DataclassException):
    """
    Raised when a faucet's spout has no level cylinder in its collision to push as its
    bar.
    """

    spout: Body
    """
    The spout.
    """

    def error_message(self) -> str:
        return f"{self.spout.name} has no level cylinder in its collision."

    def suggest_correction(self) -> str:
        return "Turn a spout whose bar is a level cylinder."


@dataclass
class SpoutNotTurned(PlanFailure):
    """
    Raised when turning a faucet's spout left it short of the position it was turned to.
    """

    spout_joint: ActiveConnection1DOF
    """
    The joint the spout turns about.
    """

    position: float
    """
    Where the spout stands after the turn, in radians.
    """

    goal: float
    """
    Where the spout was to be turned to, in radians.
    """

    def error_message(self) -> str:
        return (
            f"{self.spout_joint.name} stands at {self.position:.3f} rad after the "
            f"turn, short of {self.goal:.3f} rad."
        )

    def suggest_correction(self) -> str:
        return "Press the gripper harder against the bar, or turn further."


# %% touching


@dataclass
class NothingTouched(PlanFailure):
    """
    Raised when the tool frame went its whole way down without a body of one group
    coming to touch a body of the other.
    """

    body_names: list[str]
    """
    The names of the bodies that were to touch.
    """

    other_names: list[str]
    """
    The names of the bodies they were to touch.
    """

    distance: float
    """
    How far the tool frame went down, in metres.
    """

    def error_message(self) -> str:
        return (
            f"None of {', '.join(self.body_names)} touched any of "
            f"{', '.join(self.other_names)} within {self.distance:.3f} m."
        )

    def suggest_correction(self) -> str:
        return (
            "Start lower or above the bodies to touch, or let the tool frame go further "
            "down."
        )


# %% taking hold


@dataclass(kw_only=True)
class NoGraspFits(PlanFailure):
    """
    Raised when an object is wider than the gripper opens across every side it could be
    taken by.
    """

    body: Body
    """
    The object.
    """

    narrowest_width: float
    """
    How wide the object is across its narrowest side, in metres.
    """

    opening: float
    """
    How far apart the gripper's fingertips stand when it is open, in metres.
    """

    def error_message(self) -> str:
        """
        :return: The object, its narrowest width and how far the gripper opens.
        """
        return (
            f"{self.body.name.name} is {self.narrowest_width:.3f} m wide across its "
            f"narrowest side, but the gripper opens only {self.opening:.3f} m."
        )

    def suggest_correction(self) -> str:
        """
        :return: That another way of holding or another gripper is needed.
        """
        return (
            "Hold the object another way than across its sides, or use a gripper that "
            "opens wider."
        )


@dataclass(kw_only=True)
class NotBetweenTheFingers(PlanFailure):
    """
    Raised when the fingers closed, but not both of them touch what they were to hold.
    """

    body: Body
    """
    What the fingers were to hold.
    """

    separation: float
    """
    How far apart the fingertips stand, in metres.
    """

    def error_message(self) -> str:
        """
        :return: What is not held and how far the fingers closed.
        """
        return (
            f"{self.body.name.name} is not held: not both fingers touch it, and the "
            f"fingertips stand {self.separation:.3f} m apart."
        )

    def suggest_correction(self) -> str:
        """
        :return: That the hand has to close somewhere else.
        """
        return "Lower the hand further or close it nearer to the middle of the object."


# %% backing off


@dataclass(kw_only=True)
class NoRoomToBackOff(PlanFailure):
    """
    Raised when the base could not get clear of what the robot stands at, because there
    was no room behind it.
    """

    distance_gone: float
    """
    How far the base went back, in metres.
    """

    least_distance: float
    """
    How far back it had to go at least, in metres.
    """

    bodies_in_the_way: list[str]
    """
    The names of the bodies close to the robot where it stopped.
    """

    def error_message(self) -> str:
        return (
            f"The base went back {self.distance_gone:.3f} m, less than the "
            f"{self.least_distance:.3f} m it needs to get clear. Close to the robot: "
            f"{', '.join(self.bodies_in_the_way) or 'nothing'}."
        )

    def suggest_correction(self) -> str:
        return "Stand where there is room behind the base, or clear what is in the way."


# %% where the robot starts


@dataclass
class NoClearStandingPoseBehindTheStart(DataclassException):
    """
    Raised when the robot collides with the kitchen wherever it stands behind the start
    pose RoboCasa gives.
    """

    start_pose: Pose3Dimensional
    """
    RoboCasa's start pose, which the robot stepped back from.
    """

    maximum_distance: float
    """
    How far behind the start pose the robot stood at most.
    """

    def error_message(self) -> str:
        return (
            f"The robot collides with the kitchen everywhere up to "
            f"{self.maximum_distance} m behind its start pose {self.start_pose}."
        )

    def suggest_correction(self) -> str:
        return "Allow the robot to step back further, or compose another episode."


@dataclass(kw_only=True)
class NoStandBesideTheWay(DataclassException):
    """
    Raised when the robot collides with the kitchen, or stands in the way of a body it
    is to move, wherever it stands facing that body.
    """

    moving_body: Body
    """
    The body the robot is to move.
    """

    def error_message(self) -> str:
        return (
            f"The robot has no stand that is clear of the kitchen and beside the way "
            f"{self.moving_body.name} moves along."
        )

    def suggest_correction(self) -> str:
        return "Try more stands, or clear the floor beside the way of the body."


# %% finding RoboCasa's counterpart of a body


@dataclass
class NotARoboCasaObject(DataclassException):
    """
    Raised when a body is asked for the RoboCasa object it is the root of, but is the
    root of none.
    """

    body: Body
    """
    The body asked about.
    """

    def error_message(self) -> str:
        return f"{self.body.name} is the root body of no object RoboCasa placed."

    def suggest_correction(self) -> str:
        return "Ask about the root body of one of the task's objects."


@dataclass
class NotARoboCasaFixture(DataclassException):
    """
    Raised when a body is asked for the RoboCasa fixture it is the root of, but is the
    root of none.
    """

    body: Body
    """
    The body asked about.
    """

    def error_message(self) -> str:
        return f"{self.body.name} is the root body of no fixture of the kitchen."

    def suggest_correction(self) -> str:
        return "Ask about the root body of one of the kitchen's fixtures."


@dataclass(kw_only=True)
class PostureDoesNotFitTheArm(DataclassException):
    """
    Raised when an arm is to take a posture with another number of joint positions than
    it has joints.
    """

    joint_positions: int
    """
    How many joint positions the posture has.
    """

    joints: int
    """
    How many joints the arm has.
    """

    def error_message(self) -> str:
        return (
            f"A posture of {self.joint_positions} joint positions does not fit an arm "
            f"of {self.joints} joints."
        )

    def suggest_correction(self) -> str:
        return "Give one position for each joint of the arm, from the shoulder out."


@dataclass(kw_only=True)
class ObjectStillInTheSink(PlanFailure):
    """
    Raised when an object a robot was to lift out of a sink still lies inside its basin.
    """

    object_name: str
    """
    The name of the object's body.
    """

    def error_message(self) -> str:
        return f"{self.object_name} still lies inside the sink's basin."

    def suggest_correction(self) -> str:
        return "Take the object out again, by this grasp or another one."


# %% doors


@dataclass(kw_only=True)
class DoorHasNoHandle(DataclassException):
    """
    Raised when a door is to get a handle, but none of its shapes stands off its panel.
    """

    door: Door
    """
    The door.
    """

    def error_message(self) -> str:
        return f"No shape of {self.door.root.name} stands off its panel as a handle."

    def suggest_correction(self) -> str:
        return "Move the door without its handle, or annotate the handle by hand."
