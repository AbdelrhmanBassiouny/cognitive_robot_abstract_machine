"""Other stands for the rack pull, in memory."""
import numpy as np
from experiments.robocasa_atomic_tasks.oven import SlideOvenRack
from experiments.robocasa_atomic_tasks.oven_rack import PullTheOvenRackOutAction
from krrood_spatial_math.spatial_types_2_dimensional import Pose2Dimensional


def choose(pick):
    def rack_pull(self, *, episode):
        rack = self.rack(episode=episode)
        bar = rack.body.global_pose.to_np() @ rack.front_bar().origin.to_np()
        long_axis = int(np.argmax([rack.front_bar().scale.x, rack.front_bar().scale.y, rack.front_bar().scale.z]))
        half = [rack.front_bar().scale.x, rack.front_bar().scale.y, rack.front_bar().scale.z][long_axis] / 2
        start = episode.stands.start_pose.to_np()
        right = np.array([start[1, 0], -start[0, 0], 0.0])
        along = bar[:3, long_axis] * np.sign(bar[:3, long_axis] @ right)
        end = lambda sign: bar[:3, 3] + sign * (half - PullTheOvenRackOutAction.corner_inset) * along
        [torso] = episode.robot.mobile_base.torso.active_connections
        with episode.world.reset_state_context():
            torso.position = PullTheOvenRackOutAction.torso_height
            stand = pick(episode, end, right)
        print("STAND", float(stand.x), float(stand.y), float(stand.yaw), "ends", end(-1).round(3), end(1).round(3), flush=True)
        return PullTheOvenRackOutAction(arm=episode.arm, rack=rack, stand=stand)
    SlideOvenRack.rack_pull = rack_pull


flat = lambda pose: Pose2Dimensional.from_pose(pose=pose)


def right_end(): choose(lambda e, end, right: flat(e.stands.stands_facing(end(1))[0]))
def left_end(): choose(lambda e, end, right: flat(e.stands.stands_facing(end(-1))[0]))


def right_end_far():
    def pick(e, end, right):
        e.stands.candidates.number = 200
        return flat(max(e.stands.stands_facing(end(1)), key=lambda p: p.to_np()[:3, -1] @ right if p.to_np().ndim == 2 else p.to_np()[:3] @ right))
    choose(pick)


def back_to_start():
    from experiments.robocasa_atomic_tasks.oven_chain import OvenChain
    solve = OvenChain.solve
    where = {}

    def noted(self, episode):
        where["start"] = flat(episode.robot.root.global_pose)
        solve(self, episode)
    OvenChain.solve = noted
    choose(lambda e, end, right: where["start"])
