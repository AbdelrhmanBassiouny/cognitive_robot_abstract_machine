"""Film the hand from both sides instead of from the robot's head: imported by run.py when SIDE_VIEW is set."""
from pathlib import Path
import numpy as np
from experiments.robocasa_atomic_tasks.recording import RobotViewVideo

render, frame_poses = RobotViewVideo.render, RobotViewVideo.frame_poses


def smooth(points):
    out = points.copy()
    for i in range(1, len(out)):
        out[i] = out[i - 1] + 0.05 * (points[i] - out[i - 1])
    return out


def poses_with_the_eye_beside_the_hand(self):
    poses = frame_poses(self)
    hand, base = smooth(poses[:, -2, :3, 3]), poses[:, -1]
    eye = hand + self.side * 0.9 * base[:, :3, 1] - 0.25 * base[:, :3, 0]
    eye[:, 2] += 0.25
    poses[:, -3, :3, 3] = eye
    return poses


def render_both_sides(self, path, timeout=1800.0):
    done = []
    for name, self.side in (("left", 1), ("right", -1)):
        done.append(render(self, Path(path).with_stem(f"{Path(path).stem}-{name}"), timeout))
    return all(done)


RobotViewVideo.frame_poses = poses_with_the_eye_beside_the_hand
RobotViewVideo.gaze_points = lambda self, poses: smooth(poses[:, -2, :3, 3])
RobotViewVideo.render = render_both_sides
RobotViewVideo.field_of_view = 75.0
