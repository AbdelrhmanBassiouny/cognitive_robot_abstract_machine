"""
Counts how many places of the visibility map really have a free view of the milk.

Usage: ``python visibility_probe.py``, with the source tree to test on ``PYTHONPATH``.
"""

from __future__ import annotations

import numpy as np
import trimesh

from bench import Bench
from coraplex.locations.costmaps import VisibilityCostmap
from semantic_digital_twin.robots.pr2 import PR2


def surroundings(*, bench: Bench, target_name: str) -> trimesh.Trimesh:
    """
    :return: Everything that can block the view of the target, in the world frame.
    """
    robot_bodies = set(bench.robot.bodies)
    return trimesh.util.concatenate(
        [
            body.combined_mesh.copy().apply_transform(body.global_transform.to_np())
            for body in bench.world.bodies_with_collision
            if body not in robot_bodies and body.name.name != target_name
        ]
    )


def count_free_views(
    *, target_name: str, camera_height: float = 1.4
) -> tuple[int, int]:
    """
    :return: How many sampled places see the target, and how many were sampled.
    """
    bench = Bench(robot_type=PR2)
    bench.put_robot(stand=(8, 8), target=target_name)
    costmap = VisibilityCostmap(
        minimum_height=camera_height - 0.1,
        maximum_height=camera_height + 0.1,
        world=bench.world,
        width=200,
        height=200,
        resolution=0.05,
        origin=bench.world.get_body_by_name(name=target_name).global_pose,
    )
    cameras = np.array(
        [
            [float(pose.x), float(pose.y), camera_height]
            for pose in costmap.sample(number_of_samples=1500, seed=1)
        ]
    )
    views = bench.position(body_name=target_name) - cameras
    distances = np.linalg.norm(views, axis=1)
    hits, rays, _ = surroundings(
        bench=bench, target_name=target_name
    ).ray.intersects_location(cameras, views / distances[:, None], multiple_hits=False)
    free_distances = np.full(len(cameras), np.inf)
    free_distances[rays] = np.linalg.norm(hits - cameras[rays], axis=1)
    return int((free_distances > distances - 0.05).sum()), len(cameras)


if __name__ == "__main__":
    seen, sampled = count_free_views(target_name="milk.stl")
    print(f"sees the milk from {seen} of {sampled} places")
