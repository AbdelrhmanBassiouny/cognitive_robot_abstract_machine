. /opt/cram/env.sh; cd /home/user/cognitive_robot_abstract_machine; export PYTHONPATH=/opt/cram/stub:$PWD/experiments/src:$PYTHONPATH
PYTHONHASHSEED=$1 python - <<'P' 2>/dev/null | grep FOOD
import sys,types,os
m = types.ModuleType("experiments.robocasa_atomic_tasks.task_run_database"); m.TaskRunDatabase = None; sys.modules[m.__name__] = m
from experiments.robocasa_atomic_tasks.catalogue import TaskModule
from experiments.robocasa_atomic_tasks.robots import RobotModel
e=TaskModule.tasks_by_name["PickPlaceCounterToSink"](robot=RobotModel.PANDA_OMRON,seed=0).compose()
print("FOOD hash",os.environ["PYTHONHASHSEED"],e.task.instruction)
P
