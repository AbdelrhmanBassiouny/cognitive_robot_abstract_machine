"""Stand-in for the message package the giskard ROS client uses; the chain runs without ROS messages."""
from control_msgs.action._gripper_command import *
from control_msgs.action import _gripper_command as _m
import re
for _n in dir(_m):
    if _n.startswith("GripperCommand"):
        globals()[_n.replace("GripperCommand", "JsonAction")] = getattr(_m, _n)
