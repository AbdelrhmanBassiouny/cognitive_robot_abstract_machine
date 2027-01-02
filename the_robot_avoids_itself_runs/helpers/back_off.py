"""python back_off.py LABEL (from the root of a checkout): the hot-water step, with a record of every tick from the last action on.
Prints when each node changes its state, in simulated seconds, and for the back-off the base's way and each checked pair of the robot's own parts that is near: distance, weight, slack."""
import runpy, sys
import numpy as np
from coraplex.plans.executors import PhysicallySimulatedPlanExecutor as E
from giskardpy.motion_statechart.tasks.collision_avoidance import SelfCollisionAvoidance
label = sys.argv[1]; before = {}; log = []; places = {}
tick = E.tick
def recorded(self):
    own = lambda: {n: (n.life_cycle_state.name, getattr(n.observation_state, "name", str(n.observation_state))) for n in self.statechart.nodes}
    was = before.get(id(self), {})
    try: return tick(self)
    finally:
        now = own(); before[id(self)] = now; t = round(self.time, 3)
        for n, s in now.items():
            if was.get(n, ("new",))[0] != s[0]: log.append((t, "state", type(n).__name__, str(n.name)[:60], s[0], [type(p).__name__ for p in n.path][:3]))
            if "Stalled" in str(n.name) and was.get(n) != s and s[0] == "RUNNING": log.append((t, "sees", type(n).__name__, str(n.name)[:60], s[1], [type(p).__name__ for p in n.path][:3], [type(m).__name__ for m in getattr(n, "monitored_tasks", [])][:8], type(getattr(n, "monitored_node", None)).__name__))
        pairs = []
        for n in self.statechart.nodes:
            if hasattr(n, "checked_combinations") and n.collision_variable_manager is not None:
                m = n.collision_variable_manager; data = self.context.float_variable_data
                if (id(n), len(data.variables)) not in places:
                    at = {str(v): i for i, v in enumerate(data.variables)}
                    places[id(n), len(data.variables)] = [(c, at[str(m.get_contact_distance_symbol(contact=c))], at[str(m.get_buffer_distance_symbol(contact=c))]) for c in n.avoided_contacts]
                for c, i, j in places[id(n), len(data.variables)]:
                    d, b = float(data.data[i]), float(data.data[j])
                    if d < 0.06: pairs.append((round(d * 1000, 1), round(b * 1000, 1), c.combination.group_a.root.name.name, c.combination.group_b.root.name.name, c.rank))
        state = self.context.world.state; log.append((t, "tick", np.round(state.positions, 4).tolist(), sorted(pairs)[:6]))
E.tick = recorded
import atexit
def show():
    names = None; last = max((i for i, e in enumerate(log) if e[1] == "state" and e[2] == "LeaveTheSinkAction" and e[4] == "RUNNING"), default=0)
    part = log[last - 5:]; ticks = [e for e in part if e[1] == "tick"]; print(label, "ticks after the sink is being left", len(ticks), ticks[0][0], ticks[-1][0], flush=True)
    for e in part:
        if e[1] != "tick": print(label, *e)
    for e in ticks[:: max(1, len(ticks) // 12)] + ticks[-1:]: print(label, "PAIRS", e[0], e[3])
    print(label, "least", min((p for e in ticks for p in e[3]), default=None), "range of each state value", [round(max(c) - min(c), 3) for c in zip(*[e[2] for e in ticks])][:12])
atexit.register(show)
sys.argv = ["hot_water.py", label]; runpy.run_path(__file__.replace("back_off.py", "hot_water.py"), run_name="__main__")
