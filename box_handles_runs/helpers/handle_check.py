"""python handle_check.py OUT LAYOUT:STYLE:OVEN... : builds the kitchen, splits the handle off and compares it with the shape RoboCasa names as the door's handle (reference only)."""
import json, signal, sys
import numpy as np, mujoco
from experiments.robocasa_atomic_tasks.oven_chain import OvenChain, OvenJob
from experiments.robocasa_atomic_tasks.doors import CloseOven
from experiments.robocasa_atomic_tasks import door_handles
from experiments.robocasa_atomic_tasks.robots import RobotModel
S = door_handles.RoboCasaDoorHandleSplitter; SEEN = {}
split = S.split_handle_off


def watched(self, *, door):
    bar = self.handle_bar(door=door); SEEN["bar"] = bar; look = door.root.visual.combined_mesh
    SEEN["T"] = bar.origin.to_np() if bar is not None else None; SEEN["faces"] = None if bar is None else len(self.handle_face_centers(door=door))
    if type(bar).__name__ == "Cylinder":  # what the code before found
        v = (np.linalg.inv(bar.origin.to_np()) @ np.c_[look.vertices, np.ones(len(look.vertices))].T).T[:, :3]
        near = (np.hypot(v[:, 0], v[:, 1]) <= bar.width / 2 + .01) & (np.abs(v[:, 2]) <= bar.height / 2 + .01); SEEN["before"] = int(near[look.faces].all(axis=1).sum())
    return split(self, door=door)


S.split_handle_off = watched
for item in sys.argv[2:]:
    l, s, oven = item.split(":"); SEEN.clear(); rec = dict(layout=int(l), style=int(s), oven=oven)
    try:
        signal.alarm(150); ep = OvenChain(chain=list(OvenJob), seed=1, robot=RobotModel.PANDA_OMRON, layout=int(l), style=int(s)).compose(); signal.alarm(0)
        [door] = CloseOven().doors(ep); m = ep.environment.sim.model._model; d = ep.environment.sim.data._data
        pre = ep.environment.oven.naming_prefix
        g = next(i for i in range(m.ngeom) if (m.geom(i).name or "").startswith(pre) and "door_handle_main" in m.geom(i).name)
        b = m.geom_bodyid[g]; P = np.eye(4); q = np.zeros(9); mujoco.mju_quat2Mat(q, m.geom_quat[g]); ref = m.geom_pos[g]
        rec.update(kind=type(SEEN["bar"]).__name__, off_by_mm=round(1000 * float(np.linalg.norm(SEEN["T"][:3, 3] - ref)), 3), size=np.round(SEEN["bar"].mesh.extents, 3).tolist(), faces=SEEN["faces"], faces_before=SEEN.get("before"),
                   handle_look=np.round(door.handle.root.visual.combined_mesh.extents, 3).tolist(), door_faces=len(door.root.visual.combined_mesh.faces), pieces=len(door.handle.root.collision.shapes))
    except Exception as e: rec["error"] = f"{type(e).__name__}: {e}"[:300]
    signal.alarm(0); print(json.dumps(rec)); open(sys.argv[1], "a").write(json.dumps(rec) + "\n")
