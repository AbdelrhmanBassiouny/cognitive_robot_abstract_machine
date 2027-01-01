"""python food_facts.py OUT.json SEED... : the size and place of the food against the hand, from composed kitchens, nothing is moved."""
import json, sys, numpy as np, trimesh
from experiments.robocasa_atomic_tasks.oven_chain import OvenChain, OvenJob
from experiments.robocasa_atomic_tasks.geometry import HorizontalFootprint
from experiments.robocasa_atomic_tasks.robocasa_names import RoboCasaObjectName as N
from experiments.robocasa_atomic_tasks.robots import RobotModel
rows = []
for seed in map(int, sys.argv[2:]):
    chain = OvenChain(chain=[OvenJob("door open"), OvenJob("rack out"), OvenJob("food onto the tray")], seed=seed, robot=RobotModel.PANDA_OMRON)
    e = chain.compose()
    food, plate, tray = (e.object_body(n) for n in (N.OBJECT, N.OBJECT_CONTAINER, N.OVEN_TRAY))
    v = trimesh.transformations.transform_points(food.collision.combined_mesh.vertices, food.global_pose.to_np())
    f = HorizontalFootprint.from_body(food)
    angles = np.radians(np.arange(0, 180, 1))
    widths = np.array([np.ptp(v[:, :2] @ [np.cos(a), np.sin(a)]) for a in angles])
    b, p, t = e.bounds.of_body(food), e.bounds.of_body(plate), e.bounds.of_body(tray)
    rows.append(dict(seed=seed, language=e.environment.get_ep_meta().get("lang"), model=next((c["info"]["mjcf_path"].split("/objects/")[-1] for c in e.environment.object_cfgs if c["name"] == "obj"), None),
        container=next((c["info"]["mjcf_path"].split("/objects/")[-1] for c in e.environment.object_cfgs if c["name"] == "obj_container"), None),
        hand_opens=round(e.arm.end_effector.separation_when_open, 4), chosen_width=round(f.width, 4), narrowest_width=round(float(widths.min()), 4), length=round(f.length, 4),
        turned_degrees=round(float(min(abs(((np.degrees(np.arctan2(f.narrow_axis[1], f.narrow_axis[0])) - a + 90) % 180) - 90) for a in np.degrees(angles[widths <= widths.min() + 1e-4]))), 1),
        height=round(float(b.upper[2] - b.lower[2]), 4), middle=[round(float(x), 3) for x in f.middle], plate=[round(float(x), 3) for x in p.upper - p.lower], plate_rim_above_food_bottom=round(float(p.upper[2] - b.lower[2]), 4),
        tray=[round(float(x), 3) for x in t.upper - t.lower]))
    print(rows[-1], flush=True)
    json.dump(rows, open(sys.argv[1], "w"), indent=1)
