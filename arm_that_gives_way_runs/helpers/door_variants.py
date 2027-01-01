"""Other starts for the door, and a door that jams half way; imported by variants.py."""
import sys
from experiments.robocasa_atomic_tasks.let_down_doors import LetTheDoorDownByItsHandleAction, StandBeforeTheHandle
from servo_variants import after_moving

# seed: (sideways m, distance m, turn rad) off today's stand. The door starts shut: started ajar, it falls open by itself.
STARTS = {
    130: (0.0, 0.0, 0.0),
    131: (0.05, 0.0, 0.0),
    132: (-0.05, 0.05, 0.0),
    133: (0.0, -0.05, 0.1),
    134: (0.03, 0.05, -0.1),
    # tried before the counted runs
    140: (0.04, 0.03, -0.05),
    141: (-0.03, -0.03, 0.05),
}


def other_starts():
    """Another stand of the robot for every seed."""
    sideways, distance, turn = STARTS[int(sys.argv[sys.argv.index("--seed") + 1])]
    made = LetTheDoorDownByItsHandleAction.from_handle.__func__

    def from_handle(cls, **kw):
        stand = StandBeforeTheHandle.left_of_the_handle
        return made(cls, **kw, stand=StandBeforeTheHandle(sideways=stand.sideways + sideways, distance=stand.distance + distance, turn=stand.turn + turn))

    LetTheDoorDownByItsHandleAction.from_handle = classmethod(from_handle)


def door_jams():
    """The simulated hinge stops half way. The robot's own model of the door still says it opens fully."""
    done = []

    def jam(sync):
        if done: return
        model = sync.simulator._mj_model
        for j in range(model.njnt):
            if "oven" in model.joint(j).name and "door" in model.joint(j).name:
                low, high = model.jnt_range[j]
                furthest = 0 if abs(low) > abs(high) else 1
                done.append(j); print("JAMMED", model.joint(j).name, [low, high], end=" -> ")
                model.jnt_range[j][furthest] = (low + high) / 2
                print(model.jnt_range[j].tolist(), flush=True)
        assert len(done) == 1, done

    after_moving(jam)
