"""The change of the slow pull: the door's joint is asked to open at 0.2 rad/s instead of 2; only for a turning joint that is being opened."""
from giskardpy.motion_statechart.tasks.grasped_mechanism import ArticulateGraspedMechanism
from semantic_digital_twin.world_description.connections import ScrewAxisConnection

SPEED = 0.2


def slow_door():
    original = ArticulateGraspedMechanism.expand

    def expand(self):
        original(self)
        if not (isinstance(self.connection, ScrewAxisConnection) and self.connection.behaves_like_a_revolute_connection) or self.goal_position < self.connection.position + 0.3: return
        [hinge] = [node for node in self.nodes if node.name.startswith("hinge goal")]
        hinge.cruise_velocity = SPEED; print("SLOW DOOR: asked speed", SPEED, "goal", self.goal_position, flush=True)

    ArticulateGraspedMechanism.expand = expand
