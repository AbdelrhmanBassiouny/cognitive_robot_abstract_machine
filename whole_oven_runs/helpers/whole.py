"""Records, for a whole run: when the arm gave way and how hard the press felt, which steps ran, and where the loose things were. Measuring only."""
import atexit, gzip, json, sys
import numpy as np
from cramph.data_types import LifeCycleValue
from experiments.robocasa_atomic_tasks import giving_way, oven_chain, oven_trace

EVENTS = []
_state = {"steps": None, "n": 0, "loose": None, "time": 0.0}


def install():
    path = next(a for a in sys.argv if a.endswith(".json")).replace(".json", ".events.gz")
    before = giving_way.ArmGivingWay.before_tick

    def before_tick(self, *, executor):
        eased = self.eased_ticks
        torques = self.sense.joint_torques()
        press = self.sense.felt_press()
        before(self, executor=executor)
        t = _state["time"]
        if self.eased_ticks > eased:
            EVENTS.append(dict(t=t, eased=round(press.strength), force=np.round(press.force).tolist(), moment=np.round(press.moment, 1).tolist(), torques=np.round(torques, 1).tolist()))
        steps = [n.name for n in executor.statechart.nodes if n.life_cycle_state == LifeCycleValue.RUNNING]
        if steps != _state["steps"]:
            _state["steps"] = steps; EVENTS.append(dict(t=t, steps=steps))

    giving_way.ArmGivingWay.before_tick = before_tick
    take = oven_trace.OvenTraceRecorder.take_in_step

    def take_in_step(self, *, model, data):
        take(self, model=model, data=data)
        _state["time"] = round(float(data.time), 3); _state["n"] += 1
        if _state["loose"] is None:
            _state["loose"] = {model.body(int(model.jnt_bodyid[j])).name: int(model.jnt_bodyid[j]) for j in range(model.njnt) if model.jnt_type[j] == 0}
        if _state["n"] % 50 == 0:
            EVENTS.append(dict(t=_state["time"], loose={k: np.round(data.xpos[b], 3).tolist() for k, b in _state["loose"].items()}))

    oven_trace.OvenTraceRecorder.take_in_step = take_in_step
    solve_job = oven_chain.OvenChain.ask_for

    def ask_for(self, *, job):
        EVENTS.append(dict(t=_state["time"], job=type(job).__name__))
        return solve_job(self, job=job)

    oven_chain.OvenChain.ask_for = ask_for

    def write():
        with gzip.open(path, "wt") as f:
            for e in EVENTS: f.write(json.dumps(e) + "\n")

    atexit.register(write)
