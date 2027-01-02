"""python pairs.py : which pairs of the robot's own bodies the planner keeps apart, and which the physics lets touch."""
from experiments.robocasa_atomic_tasks.oven_chain import OvenChain, OvenJob
from experiments.robocasa_atomic_tasks.robots import RobotModel
from experiments.robocasa_atomic_tasks.episode import RoboCasaEpisode
from giskardpy.motion_statechart.tasks import collision_avoidance as ca
built = []; build = ca._SelfCollisionAvoidanceTask.build
def seen(self): out = build(self); built.append([(c.group_a.root.name.name, c.group_b.root.name.name) for c in self.checked_combinations]); return out
ca._SelfCollisionAvoidanceTask.build = seen
chain = OvenChain(chain=list(OvenJob), seed=407, robot=RobotModel.PANDA_OMRON, layout=29, style=1); ep = chain.compose(); w = ep.world
with ep.executed(chain.collision_avoidance, True):
    ep.let_physics_run(); m = w.collision_manager
    print("RULES", [type(r).__name__ for r in m.default_rules], [type(r).__name__ for r in m.ignore_collision_rules])
    m.update_collision_matrix(); own = set(ep.robot.bodies_with_collision)
    checks = m.collision_matrix.collision_checks; print("CHECKS", len(checks), "within the robot", sum(c.body_a in own and c.body_b in own for c in checks))
    ep.run([ep.create_parking_step()]); print("PAIRS of the avoidance task", built[:1])
    import mujoco; sim = ep.simulation.simulator._mj_model; ids = {n: sim.body(n).id for n in ("robot0_link5", "robot0_link6", "robot0_link0", "mobilebase0_support", "mobilebase0_fixed_support")}
    print({n: [(int(sim.geom_contype[g]), int(sim.geom_conaffinity[g])) for g in range(sim.ngeom) if sim.geom_bodyid[g] == i][:3] for n, i in ids.items()})
