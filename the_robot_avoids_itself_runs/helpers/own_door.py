"""python own_door.py OUT.jsonl own|ours LAYOUT:STYLE:SEED:OVEN : is the oven door stuck?
own  = RoboCasa's program alone: its environment, its compiled model, its solver settings; none of our modules is loaded (only the two version checks are told what they want to hear).
ours = the same kitchen as our code compiles it, with our solver settings.
No robot touches anything. 1) the door is put at every angle, no physics step: what of its solid shapes touches the oven? 2) a slowly growing torque on the door's joint opens it at 0.2 rad/s:
how much torque does each angle take, beside the door's own weight? Done with the model's own solver settings and with those of the other side."""
import json, os, sys
import mujoco, numpy as np
SPEED = float(os.environ.get("SPEED", "0.2"))
out, side, spec = sys.argv[1:4]; layout, style, seed, oven = spec.split(":"); layout, style, seed = int(layout), int(style), int(seed)
if side == "own":
    real, real_np = mujoco.__version__, np.__version__
    mujoco.__version__, np.__version__ = "3.3.1", "2.2.5"
    import robocasa.environments  # noqa
    mujoco.__version__, np.__version__ = real, real_np

    import robosuite
    from robosuite.controllers import load_composite_controller_config
    env = robosuite.make(env_name="OpenOven", robots="PandaOmron", controller_configs=load_composite_controller_config(controller=None, robot="PandaOmron"), has_renderer=False, has_offscreen_renderer=False, use_camera_obs=False, ignore_done=True, seed=seed, layout_ids=layout, style_ids=style, translucent_robot=False)
    env.reset(); m, d = env.sim.model._model, env.sim.data._data
    assert not [n for n in sys.modules if n.startswith(("experiments", "semantic_digital_twin", "giskardpy", "krrood", "cramph"))]
    fixture = type(env.fxtr).__name__; joint = [n for n in (m.joint(i).name for i in range(m.njnt)) if n.startswith(env.fxtr.name) and "door" in n]
else:
    step, M = mujoco.mj_step, []
    def first(model, data, *a, **k): M.append((model, data)) if not M else None; step(model, data, *a, **k)
    mujoco.mj_step = first
    from experiments.robocasa_atomic_tasks.oven_chain import OvenChain, OvenJob
    from experiments.robocasa_atomic_tasks.doors import CloseOven
    from experiments.robocasa_atomic_tasks.robots import RobotModel
    chain = OvenChain(chain=list(OvenJob), seed=seed, robot=RobotModel.PANDA_OMRON, layout=layout, style=style); ep = chain.compose(); fixture = "Oven"
    joint = [str(n) for n in CloseOven().joint_names(ep)]
    with ep.executed(chain.collision_avoidance, True): ep.let_physics_run()
    m, d = M[0]; mujoco.mj_step = step
    joint = [m.joint(i).name for i in range(m.njnt) if any(m.joint(i).name == j.split("/")[-1] for j in joint)]
assert len(joint) == 1, joint
j = m.joint(joint[0]).id; dof, adr = m.jnt_dofadr[j], m.jnt_qposadr[j]; b = m.jnt_bodyid[j]; name = lambda i: m.body(i).name
def under(x, top):
    while x:
        if x == top: return True
        x = m.body_parentid[x]
    return False
own = {x for x in range(m.nbody) if under(x, b)}
robot = {x for x in range(m.nbody) if name(x).startswith(("robot0", "gripper0", "mobilebase0"))}
loose = lambda x: any(m.jnt_type[m.body_jntadr[y]] == mujoco.mjtJoint.mjJNT_FREE and under(x, y) for y in range(1, m.nbody) if m.body_jntnum[y])
ignored = robot | {x for x in range(m.nbody) if loose(x)}
for g in range(m.ngeom):
    if m.geom_bodyid[g] in ignored: m.geom_contype[g] = m.geom_conaffinity[g] = 0
low, high = m.jnt_range[j]; opening = 1 if abs(high) > abs(low) else -1; span = max(abs(low), abs(high)); start = d.qpos.copy()
def touching():
    rows = {}
    for c in range(d.ncon):
        g = d.contact.geom[c]
        if (g < 0).any(): continue
        b1, b2 = m.geom_bodyid[g[0]], m.geom_bodyid[g[1]]
        if (b1 in own) != (b2 in own): k = tuple(int(x) for x in (g if b1 in own else g[::-1])); rows[k] = min(rows.get(k, 9), float(d.contact.dist[c]))
    return rows
seen = {}
for angle in np.arange(0, span + 1e-9, 0.01):
    d.qpos[:] = start; d.qpos[adr] = opening * angle; d.qvel[:] = 0; mujoco.mj_forward(m, d)
    for k, dist in touching().items(): seen.setdefault(k, []).append((round(float(angle), 2), round(dist * 1000, 2)))
shape = lambda g: dict(body=name(m.geom_bodyid[g]), kind=mujoco.mjtGeom(m.geom_type[g]).name[7:], size=np.round(m.geom_size[g], 4).tolist(), at=np.round(d.geom_xpos[g], 4).tolist(), friction=m.geom_friction[g].tolist(), margin=float(m.geom_margin[g]), gap=float(m.geom_gap[g]) if hasattr(m, "geom_gap") else None, solref=m.geom_solref[g].tolist(), solimp=m.geom_solimp[g].tolist(), condim=int(m.geom_condim[g]), contype=int(m.geom_contype[g]), conaffinity=int(m.geom_conaffinity[g]))
d.qpos[:] = start; d.qpos[adr] = 0; mujoco.mj_forward(m, d)
touch = [dict(door=shape(k[0]), other=shape(k[1]), first=v[0][0], last=v[-1][0], deepest_mm=min(e[1] for e in v)) for k, v in seen.items()]
def settings(o): return dict(integrator=int(o.integrator), cone=int(o.cone), impratio=float(o.impratio), timestep=float(o.timestep), solver=int(o.solver), iterations=int(o.iterations), noslip=int(o.noslip_iterations), disableflags=int(o.disableflags), enableflags=int(o.enableflags), margin=float(o.o_margin))
def put(values):
    for k, v in values.items():
        if k != "margin": setattr(m.opt, {"noslip": "noslip_iterations"}.get(k, k), v)
mine = settings(m.opt); others = dict(own=dict(integrator=int(mujoco.mjtIntegrator.mjINT_IMPLICITFAST), cone=int(mujoco.mjtCone.mjCONE_ELLIPTIC), impratio=10.0, timestep=0.002), ours=dict(integrator=0, cone=int(mujoco.mjtCone.mjCONE_ELLIPTIC), impratio=20.0, timestep=0.002))[side]
def open_slowly(most=400.0):
    mujoco.mj_resetData(m, d); d.qpos[:] = start; d.qpos[adr] = 0; d.qvel[:] = 0; total = 0.0; rows = {}; worst = {}; force = np.zeros(6); stuck = None; still = 0
    hold = np.array([i for i in range(m.nv) if i != dof]); inertia = None
    while d.time < 60:
        speed = opening * d.qvel[dof]; total += 100 * (SPEED - speed) * m.opt.timestep; torque = total + 20 * (SPEED - speed)
        d.qfrc_applied[:] = 0; d.qfrc_applied[dof] = opening * (min(torque, most)) + d.qfrc_bias[dof]  # the weight is carried, so what is left is what resists
        mujoco.mj_step(m, d)
        angle = opening * d.qpos[adr]; k = round(float(np.floor(angle / 0.05) * 0.05), 2); rows[k] = max(rows.get(k, -999), round(float(min(torque, most)), 1))
        for c in range(d.ncon):
            g = d.contact.geom[c]
            if (g < 0).any(): continue
            b1, b2 = m.geom_bodyid[g[0]], m.geom_bodyid[g[1]]
            if (b1 in own) != (b2 in own): mujoco.mj_contactForce(m, d, c, force); kk = " / ".join(sorted((name(b1), name(b2)))); worst[kk] = max(worst.get(kk, 0), round(float(force[0])))
        if angle >= 0.98 * span: break
        if torque >= most:
            still += 1
            if still * m.opt.timestep > 1: break
    return dict(reached=round(float(angle), 3), seconds=round(float(d.time), 1), most_torque=max(rows.values()), torque_by_angle=rows, press=worst)
rec = dict(speed=SPEED, oven=oven, side=side, kitchen=spec, fixture=fixture, mujoco=getattr(mujoco, "mj_versionString")(), joint=joint[0], span=span, damping=float(m.dof_damping[dof]), mass=float(m.body_subtreemass[b]), solid=sum(1 for g in range(m.ngeom) if m.geom_bodyid[g] in own and (m.geom_contype[g] or m.geom_conaffinity[g])), settings=mine, touch=touch, slow=open_slowly())
put(others); rec["slow_with_the_other_settings"] = open_slowly()
print("OWN_DOOR", json.dumps(rec)); open(out, "a").write(json.dumps(rec) + "\n")
