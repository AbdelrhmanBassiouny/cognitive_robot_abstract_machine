"""Stand-in so that giskardpy imports without the PR2's message package; the PandaOmron never uses it."""
from control_msgs.action import GripperCommand as Pr2GripperCommand
