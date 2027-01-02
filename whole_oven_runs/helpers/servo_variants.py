"""Changes to what the position servos are told. Prototypes, to find the cause; imported by variants.py."""
import numpy as np, mujoco
from semantic_digital_twin.adapters.multi_sim import MujocoSynchronizer
from semantic_digital_twin.world_description.world_entity import PositionServo
from experiments.robocasa_atomic_tasks import oven_rack

SEEN = {}
LOG = {"eased": 0, "ticks": 0, "hardest": 0.0}


def servos(sync, *, fingers):
    """(degree of freedom id, MuJoCo actuator) of the arm's joints, and the fingers' if asked; never the lift or the base."""
    model = sync.simulator._mj_model
    out = []
    for a in sync._world.actuators:
        if not isinstance(a, PositionServo): continue
        name = sync.element_names.element_name(entity=a)
        if "torso" in name or ("finger" in name and not fingers): continue
        out.append((a.dofs[0].id, model.actuator(name)))
    return out


def after_moving(change):
    """Run change(sync) right after the commanded movement was added to the set points."""
    original = MujocoSynchronizer._move_position_set_points

    def move(self, **kw):
        original(self, **kw)
        SEEN["sync"] = self
        change(self)

    MujocoSynchronizer._move_position_set_points = move


def relax_once():
    """Forget the stored push of the arm's joints once, just before letting go."""
    original = oven_rack.OpenTheFreeFingerAction.create_steps

    def create_steps(self):
        sync = SEEN["sync"]
        for dof, act in servos(sync, fingers=False):
            sync._position_set_points[dof] = float(sync.simulator._mj_data.actuator_length[act.id])
        return original(self)

    after_moving(lambda sync: None)
    oven_rack.OpenTheFreeFingerAction.create_steps = create_steps


def no_wind_up():
    """A set point never runs further ahead of its joint than the motor can use."""
    def clamp(sync):
        data = sync.simulator._mj_data
        for dof, act in servos(sync, fingers=True):
            reach = act.forcerange[1] / act.gainprm[0]
            at = data.actuator_length[act.id]
            sync._position_set_points[dof] = float(np.clip(sync._position_set_points[dof], at - reach, at + reach))
    after_moving(clamp)


def give_way(limit=70.0):
    """Ease the set points so that the hand presses at most limit, as the arm's motor torques tell."""
    def ease(sync):
        model, data = sync.simulator._mj_model, sync.simulator._mj_data
        arm = servos(sync, fingers=False)
        ids = [a.id for _, a in arm]
        tool = [i for i in range(model.nbody) if model.body(i).name.endswith("right_eef")][-1]
        hand = [i for i in range(model.nbody) if model.body(i).name.endswith("link7")][0]
        lever = float(np.linalg.norm(data.xpos[tool] - data.xpos[hand]))
        jp, jr = np.zeros((3, model.nv)), np.zeros((3, model.nv))
        mujoco.mj_jacBody(model, data, jp, jr, tool)
        v = [model.jnt_dofadr[model.actuator_trnid[i, 0]] for i in ids]
        J = np.vstack([jp[:, v], jr[:, v] * lever])  # the moment in newtons at the hand's length
        tau = data.actuator_force[ids]
        wrench = np.linalg.pinv(J.T, rcond=0.05) @ tau
        press = max(np.linalg.norm(wrench[:3]), np.linalg.norm(wrench[3:]))
        LOG["ticks"] += 1; LOG["hardest"] = max(LOG["hardest"], press)
        if LOG["ticks"] % 400 == 1 or (np.abs(tau).max() > 40 and LOG["ticks"] % 20 == 0):
            print("FELT", round(float(data.time), 2), [model.actuator(i).name for i in ids] if LOG["ticks"] == 1 else "", model.body(tool).name, model.body(hand).name, "lever", round(lever, 3), "tau", np.round(tau).tolist(), "wrench", np.round(wrench, 1).tolist(), "sv", np.round(np.linalg.svd(J.T)[1], 3).tolist(), flush=True)
        if press <= limit: return
        LOG["eased"] += 1
        for (dof, act), t in zip(arm, tau):
            sync._position_set_points[dof] = float(data.actuator_length[act.id] + limit / press * t / act.gainprm[0])
    after_moving(ease)
    import atexit; atexit.register(lambda: print("GIVE_WAY", LOG))


def both_fingers():
    """Let go by opening both fingers at once, before the hand wipes off the bar."""
    def create_steps(self):
        fingers = list(self.handling.arm.end_effector.finger_connections)
        from cramph.composites import Parallel
        return [Parallel(nodes=[self.hold(connections=[*self.arm_joints, self.torso]), self.base_hold(), self.open_fingers(fingers=fingers)])]
    oven_rack.OpenTheFreeFingerAction.create_steps = create_steps


def arm_gives_way():
    """The committed arm that gives way, switched on for every job."""
    from experiments.robocasa_atomic_tasks.oven_chain import OvenChain
    from experiments.robocasa_atomic_tasks import giving_way
    import atexit
    original = OvenChain.__post_init__
    def post_init(self):
        original(self); self.arm_gives_way = True
    OvenChain.__post_init__ = post_init
    made = giving_way.ArmGivingWay.from_grip.__func__
    def from_grip(cls, **kw):
        arm = made(cls, **kw)
        atexit.register(lambda: print("GIVE_WAY", "limit", arm.largest_press, "eased ticks", arm.eased_ticks, "hardest felt", round(arm.hardest_felt_press)))
        return arm
    giving_way.ArmGivingWay.from_grip = classmethod(from_grip)


def no_drive_back():
    """While the rack is pulled, the base is never told to drive towards the oven (along +y in this kitchen)."""
    import press
    original = MujocoSynchronizer._actuator_controls

    def controls(self):
        result = original(self)
        if press.running() == "pull the rack along its path":
            [name] = [n for n in result if n.endswith("base_y_vel_servo")]
            result[name] = min(result[name], 0.0)
        return result

    MujocoSynchronizer._actuator_controls = controls


def old_bound_on_the_arm_only():
    """The first form of the bound (the set point follows the joint) on the arm; the fingers free."""
    from experiments.robocasa_atomic_tasks.episode import RoboCasaEpisode
    RoboCasaEpisode.bound_finger_set_points = lambda self: None

    def clamp(sync):
        data = sync.simulator._mj_data
        for dof, act in servos(sync, fingers=False):
            reach = act.forcerange[1] / act.gainprm[0]; at = data.actuator_length[act.id]
            sync._position_set_points[dof] = float(np.clip(sync._position_set_points[dof], at - reach, at + reach))
    after_moving(clamp)
