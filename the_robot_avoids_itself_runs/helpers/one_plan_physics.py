"""python one_plan_physics.py REPORT SEED LAYOUT STYLE SIDE BACK TURN HOLD RACK_X RACK_Y : does "door open" and "rack out" once with physics, along a way that one_plan.py found.
HOLD is the number of the hold in holds_of. The arm gives way; the arm is not brought back to its start posture in between, as in the model."""
import os, sys
report, seed, os.environ["LAYOUT"], os.environ["STYLE"], *numbers = sys.argv[1:]
fixed = numbers == ["fixed"]  # the repository's own way
if not fixed: side, back, turn, hold, rack_x, rack_y = map(float, numbers)
import experiments.robocasa_atomic_tasks.oven_chain  # noqa: the version checks are relaxed first
from experiments.robocasa_atomic_tasks import oven_rack
from experiments.robocasa_atomic_tasks.doors import CloseOven, OpenOven
from experiments.robocasa_atomic_tasks.let_down_doors import LetTheDoorDownByItsHandleAction, StandBeforeTheHandle
from experiments.robocasa_atomic_tasks.oven import PullOvenRackOut
from experiments.robocasa_atomic_tasks.oven_rack import PullTheOvenRackOutAction
from experiments.robocasa_atomic_tasks.skills import OpenByTheHandleAction
import runpy
import five_seven, press, variants, weld
from one_plan import holds_of, ways_of

variants.apply("kitchen"); press.install([oven_rack.PullTheOvenRackOutAction]); chosen = {}
if "WELD" in os.environ: weld.install()  # test only: the hand fastened to the handle (1), or only the press on the own body recorded (0)


def let_the_door_down(self, ep):
    [door] = CloseOven().doors(ep); handle = door.handle; task = PullOvenRackOut()
    [dj] = [ep.joints.connection(n) for n in CloseOven().joint_names(ep)]; [rj] = [ep.joints.connection(n) for n in task.joint_names(ep)]
    _, racks, _ = ways_of(ep, door, handle, task.rack(episode=ep), dj, rj, ep.joints.world_position_at_share(dj.name.name, 1.0))
    chosen["rack"] = min(racks, key=lambda s: abs(float(s.x) - rack_x) + abs(float(s.y) - rack_y)); print("RACK STAND", float(chosen["rack"].x), float(chosen["rack"].y), float(chosen["rack"].yaw), flush=True)
    ep.run([LetTheDoorDownByItsHandleAction(
        navigate=StandBeforeTheHandle(sideways=side, distance=back, turn=turn).navigation_to_the_stand(handle=handle),
        pull=OpenByTheHandleAction(grasp_candidate=holds_of(handle)[0][int(hold)], arm=ep.arm, release_clearance=0.12))]).raise_if_failed()


def pull_the_rack_out(self, ep):
    ep.run([PullTheOvenRackOutAction(arm=ep.arm, rack=self.rack(episode=ep), stand=chosen["rack"])]).raise_if_failed()


if not fixed: OpenOven.solve, PullOvenRackOut.solve = let_the_door_down, pull_the_rack_out
sys.argv = ["run_oven_chain.py", report, "--seed", seed, "--time-limit", "5400", "--jobs", "door open", "rack out", "--arm-gives-way"]
try:
    runpy.run_path("experiments/scripts/robocasa_atomic_tasks/run_oven_chain.py", run_name="__main__")
finally:
    press.write(report.replace(".json", ".press.gz"))
    if "WELD" in os.environ: weld.write(report.replace(".json", ".own.gz"))
