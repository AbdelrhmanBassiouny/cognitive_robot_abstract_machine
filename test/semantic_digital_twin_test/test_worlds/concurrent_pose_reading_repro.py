"""
Several threads that read the pose of a body while another one moves it.

Not a test module: test_forward_kinematics_thread_safety.py runs it in its own
subprocess, because the crash it reproduces takes the whole process down.
"""

from __future__ import annotations

import itertools
import sys
import threading
import time

from krrood_spatial_math.spatial_types import (
    HomogeneousTransformationMatrix3Dimensional,
)
from semantic_digital_twin.datastructures.prefixed_name import PrefixedName
from semantic_digital_twin.world import World
from semantic_digital_twin.world_description.connections import Connection6DoF
from semantic_digital_twin.world_description.world_entity import Body

world = World()
root = Body(name=PrefixedName(name="root"))
body = Body(name=PrefixedName(name="body"))
with world.modify_world():
    world.add_kinematic_structure_entity(kinematic_structure_entity=root)
    world.add_kinematic_structure_entity(kinematic_structure_entity=body)
    connection = Connection6DoF.create_with_dofs(world=world, parent=root, child=body)
    world.add_connection(connection=connection)

stop = threading.Event()


def read_pose() -> None:
    """
    Reads the pose of the body until it no longer moves.
    """
    while not stop.is_set():
        body.global_pose.to_np()


# Switching threads often makes them meet inside CasADi often.
sys.setswitchinterval(1e-4)
readers = [threading.Thread(target=read_pose) for _ in range(3)]
for reader in readers:
    reader.start()
stop_time = time.monotonic() + float(sys.argv[1])
for step in itertools.takewhile(
    lambda _: time.monotonic() < stop_time, itertools.count()
):
    connection.origin = HomogeneousTransformationMatrix3Dimensional.from_xyz_rpy(
        x=step / 10, y=0.7, roll=0.1, pitch=0.2, yaw=0.3, reference_frame=root
    )
stop.set()
for reader in readers:
    reader.join()
