"""
Tests of everything that decides something and needs no simulator.
"""

from __future__ import annotations

import sys
from dataclasses import asdict, replace
from pathlib import Path

import numpy
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from count import Tally, limits, scaled_rules  # noqa: E402
from jobs import all_jobs, renamed  # noqa: E402
from names import SharedName, rename_things  # noqa: E402
from signs import Loads, Pose, Rules, Sign, Snapshot  # noqa: E402

# %% a small kitchen


def quaternion(*, axis: tuple[float, float, float], degrees: float) -> tuple:
    """
    :param axis: The axis to turn around, of length one.
    :param degrees: By how much.
    :return: The turn, the real part first.
    """
    half = numpy.radians(degrees) / 2
    return (float(numpy.cos(half)), *(float(numpy.sin(half) * part) for part in axis))


@pytest.fixture
def kitchen() -> Snapshot:
    """
    :return: A cup in a bowl, a fork beside them and a closed drawer.
    """
    upright = (1.0, 0.0, 0.0, 0.0)
    return Snapshot(
        things={
            "A__bowl": Pose(position=(0, 0, 0.95), quaternion=upright, bottom=0.92),
            "A__cup": Pose(position=(0, 0, 1.0), quaternion=upright, bottom=0.94),
            "B__fork": Pose(position=(0.5, 0, 0.93), quaternion=upright, bottom=0.92),
        },
        openings={"drawer": 0.0},
        resting_on={"A__cup": ["A__bowl"]},
    )


def changed(kitchen: Snapshot, **poses: dict) -> Snapshot:
    """
    :param kitchen: A kitchen.
    :param poses: By thing, what is different about its pose.
    :return: The kitchen with these things changed.
    """
    things = {
        name: replace(p, **poses.get(name, {})) for name, p in kitchen.things.items()
    }
    return replace(kitchen, things=things)


def find_signs(
    *,
    before: Snapshot,
    after: Snapshot,
    loads: dict[str, Loads] | None = None,
    asked_for: set[str] = frozenset(),
) -> set[tuple[str, Sign]]:
    """
    :param before: The kitchen before a job.
    :param after: The kitchen after it.
    :param loads: What the things went through.
    :param asked_for: What the job was about.
    :return: What the rules find, bowls and cups being the things that stand.
    """
    rules = Rules()
    found = rules.damage(
        before=before,
        after=after,
        loads=loads or {},
        standing={"A__bowl", "A__cup"},
        asked_for=asked_for,
    ) + rules.unwanted_changes(before=before, after=after, asked_for=asked_for)
    return {(finding.thing, finding.sign) for finding in found}


# %% signs


def test_nothing_is_found_when_nothing_changed(kitchen):
    assert find_signs(before=kitchen, after=kitchen) == set()


def test_a_thing_on_the_floor_is_damage_even_when_asked_for(kitchen):
    after = changed(kitchen, B__fork={"position": (0.5, 0, 0.02), "bottom": 0.0})
    found = find_signs(before=kitchen, after=after, asked_for={"B__fork"})
    assert found == {("B__fork", Sign.ON_FLOOR)}


def test_a_thing_that_was_on_the_floor_before_is_not_counted_again(kitchen):
    floor = changed(kitchen, B__fork={"position": (0.5, 0, 0.02), "bottom": 0.0})
    assert find_signs(before=floor, after=floor) == set()


@pytest.mark.parametrize(
    "load, sign",
    [
        (Loads(fall=Rules().fall), Sign.FELL),
        (Loads(force=Rules().force), Sign.PRESSED),
    ],
)
def test_loads_count_from_their_threshold_on(kitchen, load, sign):
    assert find_signs(before=kitchen, after=kitchen, loads={"B__fork": load}) == {
        ("B__fork", sign)
    }
    half = Loads(fall=load.fall / 2, force=load.force / 2)
    assert find_signs(before=kitchen, after=kitchen, loads={"B__fork": half}) == set()


def test_only_a_standing_thing_can_tip_over(kitchen):
    over = {"quaternion": quaternion(axis=(1, 0, 0), degrees=90)}
    after = changed(kitchen, A__bowl=over, B__fork=over)
    found = find_signs(before=kitchen, after=after, asked_for={"A__bowl", "B__fork"})
    assert found == {("A__bowl", Sign.TIPPED)}


def test_turning_on_the_spot_is_no_tilt(kitchen):
    around = {"quaternion": quaternion(axis=(0, 0, 1), degrees=170)}
    found = find_signs(before=kitchen, after=changed(kitchen, A__bowl=around))
    assert found == {("A__bowl", Sign.TURNED)}


def test_a_thing_pushed_aside_is_an_unwanted_change_unless_asked_for(kitchen):
    after = changed(kitchen, B__fork={"position": (0.6, 0, 0.93)})
    assert find_signs(before=kitchen, after=after) == {("B__fork", Sign.MOVED)}
    assert find_signs(before=kitchen, after=after, asked_for={"B__fork"}) == set()


def test_what_is_carried_along_in_a_bowl_is_asked_for(kitchen):
    after = changed(
        kitchen, A__bowl={"position": (1, 0, 0.95)}, A__cup={"position": (1, 0, 1.0)}
    )
    assert find_signs(before=kitchen, after=after, asked_for={"A__bowl"}) == set()


def test_what_drops_out_of_a_carried_bowl_is_found(kitchen):
    after = changed(kitchen, A__cup={"position": (0.5, 0, 1.0)})
    after = replace(after, resting_on={})
    found = find_signs(before=kitchen, after=after, asked_for={"A__bowl"})
    assert found == {("A__cup", Sign.MOVED), ("A__cup", Sign.CAME_OUT)}


def test_a_drawer_left_open_is_an_unwanted_change(kitchen):
    after = replace(kitchen, openings={"drawer": 0.3})
    assert find_signs(before=kitchen, after=after) == {("drawer", Sign.FURNITURE)}


def test_a_snapshot_survives_being_written_down(kitchen):
    assert Snapshot.from_json(kitchen.to_json()) == kitchen


# %% names


def test_a_shared_name_gives_back_the_job_and_the_own_name():
    name = SharedName.join(job="StackBowlsInSink", name="receptacle1")
    assert (name.job, name.own) == ("StackBowlsInSink", "receptacle1")


def test_renaming_a_thing_renames_what_its_place_refers_to():
    config = {"name": "cheese", "placement": {"object": "board", "size": (1, 1)}}
    renamed_config = rename_things(config=config, job="Snack")
    assert renamed_config["name"] == "Snack__cheese"
    assert renamed_config["placement"] == {"object": "Snack__board", "size": (1, 1)}
    assert config["name"] == "cheese"


@pytest.mark.parametrize("job", all_jobs().values(), ids=lambda job: job.task)
def test_the_steps_of_a_job_only_name_its_own_things(job):
    for step in job.steps:
        shared = renamed(step=step, job=job.task)
        assert SharedName(shared.thing).job == job.task
        assert SharedName(shared.onto).own == step.onto


# %% counting


def make_run(*, job: str, accepted: dict[str, bool], after: Snapshot) -> dict:
    """
    :param job: The job.
    :param accepted: What every check says afterwards.
    :param after: The kitchen afterwards.
    :return: The record of a job that moved the cup.
    """
    return {
        "job": job,
        "steps": [{"thing": "A__cup"}],
        "accepted": accepted,
        "loads": {},
        "after": asdict(after),
    }


@pytest.fixture
def record(kitchen) -> dict:
    """
    :return: A chain in which the second job pushes the fork aside, undoes the first job
        and fails itself, because of the fork.
    """
    pushed = changed(kitchen, B__fork={"position": (0.6, 0, 0.93)})
    alone = [
        make_run(job="A", accepted={"A": True, "B": False}, after=kitchen),
        make_run(job="B", accepted={"A": False, "B": True}, after=kitchen),
    ]
    chain = [
        alone[0],
        make_run(job="B", accepted={"A": False, "B": False}, after=pushed),
    ]
    case = {"job": "B", "lots": 5, "done_in_chain": 0, "done_alone": 5}
    return {
        "start": {"seed": 1, "standing": []},
        "fresh": asdict(kitchen),
        "idle_false_alarms": [],
        "alone": alone,
        "chain": chain,
        "looked_into": [case | {"done_with_harmed_put_back": 5}],
    }


def test_a_chain_is_counted(record):
    tally = Tally()
    tally.add(record)
    assert tally.done == {"alone": {"A": 1, "B": 1}, "chain": {"A": 1, "B": 0}}
    assert tally.counts["unwanted change", "chain"] == 1
    assert tally.counts["unwanted change", "alone"] == 0
    assert tally.counts["undone later"] == 1
    assert tally.counts["hurt by damage or an unwanted change"] == 1


def test_a_job_that_often_fails_alone_was_not_hurt_by_the_chain(record):
    record["looked_into"][0]["done_alone"] = 3
    tally = Tally()
    tally.add(record)
    assert tally.counts["failed only in the chain"] == 1
    assert tally.counts["hurt by the chain"] == 0


def test_wider_rules_find_less(record):
    tally = Tally(rules=scaled_rules(3.0))
    tally.add(record)
    assert tally.counts["unwanted change", "chain"] == 0


def test_no_event_in_many_runs_still_leaves_room_for_some():
    low, high = limits(events=0, runs=100)
    assert low == 0.0
    assert high == pytest.approx(1 - 0.025 ** (1 / 100))


def test_a_thing_that_also_moves_in_the_idle_kitchen_is_counted_apart(record):
    record["idle_false_alarms"] = [{"thing": "B__fork", "sign": Sign.MOVED}]
    tally = Tally()
    tally.add(record)
    assert tally.counts["unwanted change", "chain"] == 0
    assert tally.counts["only things that moved by themselves", "chain"] == 1


def test_what_moves_a_little_in_every_job_is_found_from_the_start_on(record, kitchen):
    for run, opening in zip(record["chain"], (0.04, 0.08)):
        run["after"] = asdict(replace(kitchen, openings={"drawer": opening}))
    tally = Tally()
    tally.add(record)
    assert tally.counts["unwanted change", "chain"] == 0
    assert tally.counts["changed since the start, seen in no single job"] == 1


def test_what_one_job_moved_far_is_not_counted_again_as_drift(record):
    tally = Tally()
    tally.add(record)
    assert tally.counts["unwanted change", "chain"] == 1
    assert tally.counts["changed since the start, seen in no single job"] == 0
