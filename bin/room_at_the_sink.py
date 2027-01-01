"""How much room the base has behind it at the start of a sink task, by geometry alone, in each layout.   python room_at_the_sink.py LAYOUT_NUMBER..."""
import sys, time, types
from experiments.robocasa_atomic_tasks.robots import RobotModel
from experiments.robocasa_atomic_tasks.sink import TurnOffSinkFaucet, SinkActions
from experiments.robocasa_atomic_tasks.sink_actions import LeaveTheSinkAction
from krrood.entity_query_language.factories import evaluate_condition
from semantic_digital_twin.adapters.robocasa_dataset.mujoco_compat import robocasa_version_assertions_relaxed
with robocasa_version_assertions_relaxed():
    from robocasa.models.scenes.scene_registry import LayoutType
for number in map(int, sys.argv[1:]):
    began = time.time()
    try:
        episode = TurnOffSinkFaucet(robot=RobotModel.PANDA_OMRON, layout=LayoutType(number)).compose()
        place = types.SimpleNamespace(robot=episode.robot, world=episode.world)
        room = 1.0
        for step in range(1, 21):
            place.base_back_off = step * 0.05
            if evaluate_condition(LeaveTheSinkAction.space_behind_the_base(place).occupied(episode.world, list(episode.robot.bodies))):
                room = (step - 1) * 0.05
                break
        print("ROOM", number, "at least", round(room, 2), "in", round(time.time() - began), "s", flush=True)
    except Exception as error:
        print("ROOM", number, "not known:", type(error).__name__, str(error)[:150], flush=True)
