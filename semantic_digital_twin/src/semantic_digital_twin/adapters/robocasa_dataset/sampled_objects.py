"""
The objects RoboCasa samples for an episode: sampled alike whenever the seed is the
same, and written down, so that runs are compared only where they had the same ones.
"""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
from functools import wraps
from pathlib import Path
from unittest.mock import patch

from typing_extensions import TYPE_CHECKING, Any, Iterator, Self

from semantic_digital_twin.adapters.robocasa_dataset.exceptions import (
    RunsWithDifferentObjectsError,
)

if TYPE_CHECKING:
    from robocasa.environments.kitchen.kitchen import Kitchen

# %% the order of the regions


@contextmanager
def counter_regions_in_a_fixed_order() -> Iterator[None]:
    """
    Within the context, RoboCasa's counters name their regions in the order of where
    they lie.

    RoboCasa goes through a set, so a seed otherwise picks another region, and with it
    another food, from one process to the next.
    """
    from robocasa.models.fixtures.counter import Counter

    get_reset_regions = Counter.get_reset_regions

    @wraps(get_reset_regions)
    def get_ordered_reset_regions(*args: Any, **kwargs: Any) -> dict[str, Any]:
        regions = get_reset_regions(*args, **kwargs)
        in_order = sorted(
            regions.values(),
            key=lambda region: [*region["offset"], *region["size"]],
        )
        return dict(zip(regions, in_order))

    with patch.object(Counter, "get_reset_regions", get_ordered_reset_regions):
        yield


# %% the objects of a run


@dataclass(kw_only=True)
class SampledObject:
    """
    An object RoboCasa sampled for an episode, as it was placed.
    """

    name: str
    """
    What the task calls the object.
    """

    model: str
    """
    The model file of the object, below RoboCasa's assets.
    """

    size: list[float]
    """
    The extents of the object along its own axes, in metres.
    """

    position: list[float]
    """
    Where the object was placed in the kitchen, in metres.
    """

    orientation: list[float]
    """
    How the object was turned, as a quaternion with its scalar first.
    """


@dataclass(kw_only=True)
class SampledObjects:
    """
    The objects RoboCasa sampled for a run.
    """

    objects: list[SampledObject]
    """
    The objects, in the order the task names them.
    """

    @classmethod
    def from_environment(cls, *, environment: Kitchen) -> Self:
        """
        :param environment: A reset environment.
        :return: The objects sampled at its reset.
        """
        from robocasa.models import assets_root

        sampled = []
        for name, model in environment.objects.items():
            position, orientation, _ = environment.object_placements[name]
            sampled.append(
                SampledObject(
                    name=name,
                    model=str(Path(model.mjcf_path).relative_to(assets_root)),
                    size=[float(extent) for extent in model.size],
                    position=[float(coordinate) for coordinate in position],
                    orientation=[float(part) for part in orientation],
                )
            )
        return cls(objects=sampled)

    def raise_if_different(self, *, other: SampledObjects) -> None:
        """
        :param other: The objects of the run this one is compared with.
        :raises RunsWithDifferentObjectsError: If an object differs in its model, its
            size or its place, as the runs then did not do the same thing.
        """
        if self != other:
            raise RunsWithDifferentObjectsError(first=self, second=other)
