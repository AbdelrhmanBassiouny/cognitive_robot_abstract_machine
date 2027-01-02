"""Which pairs are nearer than the planner's buffer where a job starts, over the first places it looks at."""
import types,sys
m = types.ModuleType("experiments.robocasa_atomic_tasks.task_run_database"); m.TaskRunDatabase = None; sys.modules[m.__name__] = m
from experiments.robocasa_atomic_tasks.catalogue import TaskModule
from experiments.robocasa_atomic_tasks.robots import RobotModel
from experiments.robocasa_atomic_tasks import stands
K=[c for c in vars(stands).values() if isinstance(c,type) and "keeps_clear" in vars(c)][0]; old=K.keeps_clear; n=[0]
def look(self,*a,**k):
    cm=self.world.collision_manager; own=set(self.robot.bodies_with_collision); r=old(self,*a,**k); n[0]+=1
    near=sorted((round(c.distance*1000,1),c.body_a.name.name,c.body_b.name.name,"own" if c.body_a in own and c.body_b in own else "kitchen") for c in cm.compute_collisions().contacts if (c.body_a in own or c.body_b in own) and c.distance<cm.get_buffer_zone_distance(body_a=c.body_a,body_b=c.body_b))
    if n[0]<=8: print("PLACE",n[0],r,near)
    return r
K.keeps_clear=look
for t in ("TurnSinkSpout","CloseOven"):
    n[0]=0
    try: TaskModule.tasks_by_name[t](robot=RobotModel.PANDA_OMRON,seed=0,physics=True).compose()
    except Exception as x: print(t,type(x).__name__)
