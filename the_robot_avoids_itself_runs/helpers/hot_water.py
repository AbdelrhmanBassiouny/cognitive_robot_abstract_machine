"""python hot_water.py LABEL (from the root of a checkout): turns the water hot as the repository's test does and says why the last step is refused.
It only looks: the lever's angle, the message of each refused way, and the robot's own nearest parts when the job ended, measured on the shapes."""
import itertools, logging, sys
sys.path.insert(0, "test")
from trimesh.collision import CollisionManager
from experiments_test.robocasa_atomic_tasks_test.test_sink_actions import SinkOfAnEpisode
from experiments.robocasa_atomic_tasks.robots import RobotModel
from experiments.robocasa_atomic_tasks.sink import AdjustWaterTemperature


class Reasons(logging.Handler):
    said = []
    def emit(self, r):
        self.said.append(r.getMessage())


def nearest(robot):
    """The distances of the robot's own pairs that the new rule checks, smallest first, in mm."""
    own = {b.name.name: b for b in robot.bodies_with_collision}; solid = {}
    for n, b in own.items():
        solid[n] = CollisionManager()
        for i, s in enumerate(b.collision): solid[n].add_object(str(i), s.mesh, b.global_pose.to_np() @ s.origin.to_np())
    chain = ["robot0_link0", *(f"robot0_link{i}" for i in range(1, 8)), "gripper0_right_right_gripper", "gripper0_right_leftfinger", "gripper0_right_rightfinger", "gripper0_right_finger_joint1_tip", "gripper0_right_finger_joint2_tip"]
    place = {n: min(i, 8) for i, n in enumerate(chain)}; found = []
    for a, b in itertools.combinations(own, 2):
        i, j = place.get(a, 0), place.get(b, 0)
        if abs(i - j) < 2: continue
        found.append((round(float(solid[a].min_distance_other(solid[b])) * 1000, 1), a, b))
    return sorted(found)[:8]


log = logging.getLogger("coraplex.plans"); log.disabled = False; log.addHandler(Reasons()); log.setLevel(logging.INFO)
episode = AdjustWaterTemperature(robot=RobotModel("panda_omron")).compose()
with episode.executed(physics=True):
    sink = SinkOfAnEpisode(episode=episode, composed=episode.simulation.take_snapshot())
    print(sys.argv[1], "lift", episode.run([sink.lift_the_hand_out()]).succeeded)
    action = sink.turn_the_water_hot(); Reasons.said.clear()
    outcome = episode.run([action]); joint = action.temperature_joint
    print(sys.argv[1], "hot", outcome.succeeded, type(outcome.failure).__name__, "lever", round(joint.position, 3), "goal", round(action.swing_goal(), 3))
    chart = action.statechart if outcome.failure is None else outcome.failure.node.statechart
    for n in chart.nodes: 
        if n.life_cycle_state.name not in ("NOT_STARTED",): print(sys.argv[1], "NODE", n.life_cycle_state.name, getattr(n.observation_state, "name", n.observation_state), type(n).__name__, str(getattr(n, "name", ""))[:90])
    f = outcome.failure
    while f is not None: print(sys.argv[1], "CAUSE", type(f).__name__, str(f)[:3000]); f = f.__cause__
    for m in Reasons.said: print(sys.argv[1], "REASON", m[:1800])
    for c in episode.robot.root and episode.world.connections:
        if "robot0_joint" in c.name.name: print(c.name.name, round(c.position, 3), end="; ")
    print(); print(sys.argv[1], "nearest", nearest(episode.robot))
