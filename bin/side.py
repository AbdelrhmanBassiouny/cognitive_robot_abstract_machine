import sys,types
m=types.ModuleType("experiments.robocasa_atomic_tasks.task_run_database"); m.TaskRunDatabase=None; sys.modules[m.__name__]=m
import numpy as np
from experiments.robocasa_atomic_tasks.pick_place import PickPlaceCounterToOven
from experiments.robocasa_atomic_tasks.oven_chain import OvenChain,OvenJob
from experiments.robocasa_atomic_tasks.robots import RobotModel
from experiments.robocasa_atomic_tasks.robocasa_names import RoboCasaObjectName as N
from experiments.robocasa_atomic_tasks.geometry import HorizontalFootprint as H
import inspect
print(inspect.signature(PickPlaceCounterToOven), [f for f in PickPlaceCounterToOven.__dataclass_fields__])
for s in map(int,sys.argv[1:]):
    e=PickPlaceCounterToOven(robot=RobotModel.PANDA_OMRON,seed=s).compose()
    b=e.object_body(N.OBJECT); o=H.from_body(b); n=H.along_each_side(body=b)[0]
    y=e.arm.end_effector.tool_frame.global_pose.to_np()
    a=lambda v: round(float(np.degrees(np.arctan2(v[1],v[0]))))
    print("SIDE",s,"old",a(o.narrow_axis),round(o.width,4),"new",a(n.narrow_axis),round(n.width,4),"hand yaw closing",a(e.arm.end_effector.fingertips.closing_axis.to_np()[:3] @ y[:3,:3].T),flush=True)
