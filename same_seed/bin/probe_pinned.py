"""Compose one task, no physics, and write down what the seed gave.
python compose_probe.py OUT TASK SEED plain|first_seen|last_seen LAYOUTnnn
first_seen / last_seen put a fixed order in place of RoboCasa's set of counter tops, in this process only."""
import builtins, hashlib, json, re, sys, time, types
m = types.ModuleType("experiments.robocasa_atomic_tasks.task_run_database"); m.TaskRunDatabase = None; sys.modules[m.__name__] = m
from experiments.robocasa_atomic_tasks.catalogue import TaskModule
from experiments.robocasa_atomic_tasks.oven_chain import OvenChain
from experiments.robocasa_atomic_tasks.robots import RobotModel
import experiments, robocasa.models.fixtures.counter as counter
from robocasa.models.scenes.scene_registry import LayoutType
from robocasa.environments.kitchen.kitchen import Kitchen
out, name, seed, mode = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
rec = dict(task=name, seed=seed, mode=mode, layout=sys.argv[5], code=list(experiments.__path__)[0], loads=0, tops=[])
def tops(elements):
    elements = list(elements); unique = list(dict.fromkeys(elements))
    chosen = {"plain": list(builtins.set(elements)), "first_seen": unique, "last_seen": unique[::-1]}[mode]
    rec["tops"].append([unique.index(e) for e in chosen]); return chosen
counter.set = tops
# the pin: hand the regions over in the order of where they are, whatever order the set gave
regions = counter.Counter.get_reset_regions
def sorted_regions(self, *a, **k): return dict(sorted(regions(self, *a, **k).items(), key=lambda r: [*map(float, r[1]["offset"]), *map(float, r[1]["size"])]))
counter.Counter.get_reset_regions = sorted_regions
load = Kitchen._load_model
def loading(self, *a, **k): rec["loads"] += 1; return load(self, *a, **k)
Kitchen._load_model = loading
start = time.time()
try:
    if name == "OvenChain": e = OvenChain(robot=RobotModel.PANDA_OMRON, seed=seed).compose()
    else: e = TaskModule.tasks_by_name[name](robot=RobotModel.PANDA_OMRON, seed=seed, layout=LayoutType[sys.argv[5]]).compose()
    env = e.environment
    rec["instruction"] = e.task.instruction
    rec["objects"] = {}
    for c in env.object_cfgs:
        o = env.objects[c["name"]]; p = env.object_placements[c["name"]]
        rec["objects"][c["name"]] = dict(model="/".join(c["info"]["mjcf_path"].split("/")[-3:-1]), size=[round(float(x), 5) for x in o.size], position=[round(float(x), 5) for x in p[0]], rotation=[round(float(x), 5) for x in p[1]])
    rec["robot"] = e.robot.root.global_pose.to_np()[:3].round(5).tolist()
    rec["generator"] = hashlib.md5(repr(env.rng.bit_generator.state).encode()).hexdigest()[:8]
except Exception as x: rec["failure"] = f"{type(x).__name__}: {str(x)[:200]}"
rec["seconds"] = round(time.time() - start)
json.dump(rec, open(out, "w")); print(json.dumps(rec))
