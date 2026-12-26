"""
Tries to open one kitchen that holds several jobs, and writes down whether it opened and
which things found no place.

Needs `semantic_digital_twin` beside the simulator, see the README.

python open_kitchens.py <seed> <height of the counters, 1 as built> <folder> <job> [...]
"""

from __future__ import annotations

import json
import random
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable
from unittest.mock import patch

# Imported first, since it lets the benchmark run with newer versions of its libraries.
from semantic_digital_twin.adapters.robocasa_dataset.layout import RoboCasaLayout

import robosuite
from robocasa.models.scenes.scene_registry import LayoutType
from robocasa.utils.errors import PlacementError
from robocasa.utils.placement_samplers import UniformRandomSampler

from shared_kitchen import SharedKitchen, shared_kitchen_class

# %% what is written down


@dataclass(kw_only=True)
class Opening:
    """
    One try to open a kitchen.
    """

    jobs: tuple[str, ...]
    """
    The benchmark's classes.
    """

    seed: int
    """
    The seed the benchmark draws the things and their places with.
    """

    height: float
    """
    By how much the height of everything that stands on the floor is multiplied.
    """

    layout: int = 0
    """
    The number of the room and of its style, drawn by lot from the seed.
    """

    opened: bool = False
    """
    Whether everything found a place.
    """

    cannot_be_lowered: list[int] = field(default_factory=list)
    """
    The rooms the lot named before this one, which do not open with lower counters.
    """

    without_place: dict[str, int] = field(default_factory=dict)
    """
    By thing, how often no place was found for it.
    """

    seconds: float = 0.0
    """
    How long it took.
    """

    error: str = ""
    """
    What the benchmark said if it gave up.
    """

    accepted_at_start: dict[str, bool] = field(default_factory=dict)
    """
    What each job's own check says before anything was done.
    """

    instructions: dict[str, str] = field(default_factory=dict)
    """
    Each job's own instruction.
    """

    def _watched_(self, look_for_place: Callable) -> Callable:
        """
        :param look_for_place: The benchmark's own method that looks for a place for one
            thing.
        :return: The same method, which also writes down where it fails.
        """

        def find_place(sampler: UniformRandomSampler, *given: Any, **named: Any) -> Any:
            """
            Passes everything on, and counts the things without a place.
            """
            try:
                return look_for_place(sampler, *given, **named)
            except PlacementError:
                count = self.without_place.get(sampler.name, 0)
                self.without_place[sampler.name] = count + 1
                raise

        return find_place

    def _draw_layout_(self, *, numbers: list[int]) -> dict[str, dict] | None:
        """
        Draws the room by lot, and the next one if it cannot be lowered. The benchmark
        applies a change to every piece of furniture with the same name, so a room can
        only be lowered if all pieces with one name need the same change.

        :param numbers: The rooms to draw from.
        :return: What has to be changed in the room to lower it.
        """
        for number in random.Random(self.seed).sample(numbers, len(numbers)):
            self.layout = number
            if self.height == 1:
                return None
            plan = RoboCasaLayout.from_layout_type(layout=LayoutType(number))
            changes = plan.fixture_updates_for_counter_height(
                counter_height=self.height * plan.counter_height
            )
            wanted = {
                (piece.group, piece.row, piece.name): (
                    piece.height_scaling_update(factor=self.height)
                    if piece.is_floor_standing
                    else {}
                )
                for piece in plan.fixtures
            }
            if all(
                changes.get(name, {}) == change
                for (_, _, name), change in wanted.items()
            ):
                return changes
            self.cannot_be_lowered.append(number)

    def open(self) -> SharedKitchen | None:
        """
        :return: The kitchen, or nothing if it did not open.
        """
        room_class = shared_kitchen_class(self.jobs)
        numbers = [n for n in range(1, 61) if n not in room_class.EXCLUDE_LAYOUTS]
        changes = self._draw_layout_(numbers=numbers)
        watched = self._watched_(UniformRandomSampler.sample)
        start = time.monotonic()
        try:
            with patch.object(UniformRandomSampler, "sample", watched):
                kitchen = robosuite.make(
                    env_name=room_class.__name__,
                    robots="PandaOmron",
                    layout_ids=self.layout,
                    style_ids=self.layout,
                    has_renderer=False,
                    has_offscreen_renderer=False,
                    use_camera_obs=False,
                    control_freq=20,
                    ignore_done=True,
                    seed=self.seed,
                    update_fxtr_cfg_dict=changes,
                )
                kitchen.reset()
        except RuntimeError as error:
            self.error = str(error)
            return None
        finally:
            self.seconds = time.monotonic() - start
        self.opened = True
        self.accepted_at_start = kitchen.accepted()
        self.instructions = kitchen.instructions()
        return kitchen


if __name__ == "__main__":
    opening = Opening(
        seed=int(sys.argv[1]), height=float(sys.argv[2]), jobs=tuple(sys.argv[4:])
    )
    opening.open()
    name = f"{len(opening.jobs)}_jobs_{opening.height}_{opening.seed}.json"
    Path(sys.argv[3], name).write_text(json.dumps(asdict(opening), indent=1))
    print(name, opening.opened, round(opening.seconds), opening.without_place)
