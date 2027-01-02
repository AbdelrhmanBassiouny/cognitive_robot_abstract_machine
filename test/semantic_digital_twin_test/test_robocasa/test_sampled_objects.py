"""
Tests of what RoboCasa samples for a seed: that a seed gives the same scene in every
run, and that runs with other objects are not compared.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

pytest.importorskip("robocasa", reason="robocasa is not installed")
pytest.importorskip("robosuite", reason="robosuite is not installed")

from robocasa.models import assets_root
from robocasa.models.fixtures import counter
from robocasa.models.fixtures.counter import Counter
from robocasa.models.scenes.scene_registry import LayoutType, StyleType

from semantic_digital_twin.adapters.robocasa_dataset.exceptions import (
    RunsWithDifferentObjectsError,
)
from semantic_digital_twin.adapters.robocasa_dataset.sampled_objects import (
    SampledObject,
    SampledObjects,
    counter_regions_in_a_fixed_order,
)

# %% the order of the regions


@pytest.mark.parametrize("order", [(0, 1, 2), (2, 1, 0)])
def test_the_regions_of_a_counter_come_in_the_order_of_their_places(monkeypatch, order):
    regions = [
        {"offset": [-1.0, 0.0, 0.5], "size": [0.4, 0.6]},
        {"offset": [1.0, 0.0, 0.5], "size": [0.3, 0.6]},
        {"offset": [1.0, 0.0, 0.5], "size": [0.4, 0.6]},
    ]
    monkeypatch.setattr(
        Counter,
        "get_reset_regions",
        lambda _: {
            f"geom_{place}": regions[index] for place, index in enumerate(order)
        },
    )
    unordered = Counter.get_reset_regions

    with counter_regions_in_a_fixed_order():
        ordered = Counter.get_reset_regions(None)

    assert list(ordered.items()) == [
        (f"geom_{place}", region) for place, region in enumerate(regions)
    ]
    assert Counter.get_reset_regions is unordered


@pytest.mark.parametrize("order", [list, lambda tops: list(reversed(tops))])
def test_a_seed_samples_the_same_objects_in_whatever_order_the_counter_tops_come(
    monkeypatch, robocasa_loader, order
):
    """
    RoboCasa puts the tops of a counter into a set, whose order is another one in every
    process, so a list in a given order stands in for it.
    """
    monkeypatch.setattr(counter, "set", order, raising=False)

    sampled = SampledObjects.from_environment(
        environment=robocasa_loader.build_task_environment(
            task_name="PickPlaceCounterToSink",
            layout_id=LayoutType.LAYOUT001,
            style_id=StyleType.STYLE001,
            seed=0,
        )
    )

    assert [Path(each.model).parent.name for each in sampled.objects] == [
        "can_4",
        "fish_1",
        "canned_food_1",
    ]


# %% the objects of a run


@pytest.fixture
def broccoli() -> SampledObjects:
    """
    The objects of a run with one broccoli.
    """
    return SampledObjects(
        objects=[
            SampledObject(
                name="obj",
                model="objects/objaverse/broccoli/broccoli_1/model.xml",
                size=[0.07, 0.09, 0.07],
                position=[1.5, -0.5, 1.0],
                orientation=[1.0, 0.0, 0.0, 0.0],
            )
        ]
    )


def test_runs_with_the_same_objects_may_be_compared(broccoli):
    broccoli.raise_if_different(other=replace(broccoli))


@pytest.mark.parametrize(
    "difference",
    [
        {"model": "objects/objaverse/broccoli/broccoli_2/model.xml"},
        {"size": [0.07, 0.09, 0.08]},
        {"position": [1.5, -0.5, 1.0001]},
        {"orientation": [0.0, 0.0, 0.0, 1.0]},
    ],
)
def test_runs_with_different_objects_are_not_compared(broccoli, difference):
    other = SampledObjects(objects=[replace(broccoli.objects[0], **difference)])

    with pytest.raises(RunsWithDifferentObjectsError) as raised:
        broccoli.raise_if_different(other=other)

    assert raised.value.first is broccoli
    assert raised.value.second is other


def test_the_objects_are_read_from_the_environment_they_were_sampled_in(
    robocasa_loader,
):
    environment = robocasa_loader.build_task_environment(
        task_name="PickPlaceCounterToSink",
        layout_id=LayoutType.LAYOUT001,
        style_id=StyleType.STYLE001,
        seed=7,
    )

    sampled = SampledObjects.from_environment(environment=environment)

    assert [each.name for each in sampled.objects] == list(environment.objects)
    for each in sampled.objects:
        model = environment.objects[each.name]
        assert f"{assets_root}/{each.model}" == model.mjcf_path
        assert each.size == pytest.approx(model.size)
        # the object sinks a little after it was placed
        assert each.position[:2] == pytest.approx(
            environment.sim.data.get_body_xpos(model.root_body)[:2].tolist(), abs=0.01
        )
