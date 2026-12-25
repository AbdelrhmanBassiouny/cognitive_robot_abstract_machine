"""
One kitchen of the benchmark that holds the things of several of its tasks, where each
task still runs its own setup and its own check.

Runs in the simulator's Python environment, see the README.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any
from unittest.mock import patch

from robocasa.environments.kitchen.kitchen import REGISTERED_KITCHEN_ENVS, Kitchen
from robocasa.models.fixtures import Fixture

from names import SharedName, rename_things

# %% one task's view


class OwnView:
    """
    Put in front of a task's class: the task sees only its own things, and takes
    everything else from the shared kitchen.
    """

    def __init__(self, *, kitchen: SharedKitchen, job: str) -> None:
        """
        :param kitchen: The kitchen all jobs share.
        :param job: The benchmark's class.
        """
        self.kitchen = kitchen
        self.job = job
        self._ep_meta = {}
        # The task sets its own options; the kitchen itself is there already.
        with patch.object(Kitchen, "__init__", lambda *_, **__: None):
            super().__init__()

    def __getattr__(self, name: str) -> Any:
        """
        :param name: What the task looks for and does not have itself.
        :return: What the shared kitchen has under this name.
        """
        if name.startswith("__") or name == "kitchen":
            raise AttributeError(name)
        return getattr(self.kitchen, name)

    @property
    def objects(self) -> dict[str, object]:
        """
        :return: The task's things by the task's own names.
        """
        return {
            SharedName(name).own: thing
            for name, thing in self.kitchen.objects.items()
            if SharedName(name).job == self.job
        }

    @property
    def obj_body_id(self) -> dict[str, int]:
        """
        :return: The simulator's bodies by the task's own names and by those of the shared
            kitchen, since the benchmark's helpers use both.
        """
        bodies = self.kitchen.obj_body_id
        own = {name: bodies[thing.name] for name, thing in self.objects.items()}
        return {**bodies, **own}

    @property
    def object_cfgs(self) -> list[dict]:
        """
        :return: The descriptions of the task's things by the task's own names.
        """
        return [
            {**config, "name": SharedName(config["name"]).own}
            for config in self.kitchen.object_cfgs
            if SharedName(config["name"]).job == self.job
        ]

    @property
    def furniture(self) -> dict[str, Fixture]:
        """
        :return: The furniture the task refers to, by the task's own names.
        """
        return {
            name: value
            for name, value in vars(self).items()
            if isinstance(value, Fixture)
        }


# %% the kitchen


class SharedKitchen(Kitchen):
    """
    A kitchen that holds the things of several tasks.

    :cvar jobs: The benchmark's classes, set by :func:`shared_kitchen_class`.
    """

    jobs: tuple[str, ...] = ()

    def _setup_kitchen_references(self) -> None:
        super()._setup_kitchen_references()
        self.views = {}
        for job in self.jobs:
            task = REGISTERED_KITCHEN_ENVS[job]
            view_class = type(f"{job}View", (OwnView, task), {})
            view = view_class(kitchen=self, job=job)
            view._setup_kitchen_references()
            self.views[job] = view
        self.init_robot_base_ref = self.views[self.jobs[0]].init_robot_base_ref
        self.fixture_refs = {
            SharedName.join(job=job, name=name): fixture
            for job, view in self.views.items()
            for name, fixture in view.furniture.items()
        }

    def _get_obj_cfgs(self) -> list[dict]:
        configs = [
            rename_things(config=config, job=job)
            for job, view in self.views.items()
            for config in view._get_obj_cfgs()
        ]
        for config in configs:
            if SharedName(config["name"]).job != self.jobs[0]:
                config.pop("init_robot_here", None)
        return configs

    def _setup_scene(self) -> None:
        super()._setup_scene()
        for view in self.views.values():
            view._setup_scene()

    def accepted(self) -> dict[str, bool]:
        """
        :return: What each task's own check says now.
        """
        return {job: bool(view._check_success()) for job, view in self.views.items()}

    def instructions(self) -> dict[str, str]:
        """
        :return: Each task's own instruction.
        """
        return {
            job: deepcopy(view.get_ep_meta()["lang"])
            for job, view in self.views.items()
        }


def shared_kitchen_class(jobs: tuple[str, ...]) -> type[SharedKitchen]:
    """
    :param jobs: The benchmark's classes.
    :return: The class of a kitchen that holds them, which leaves out every room and style
        one of the tasks leaves out.
    """
    tasks = [REGISTERED_KITCHEN_ENVS[job] for job in jobs]
    return type(
        "SharedKitchenOf" + "And".join(jobs),
        (SharedKitchen,),
        {
            "jobs": tuple(jobs),
            "EXCLUDE_LAYOUTS": sorted({n for t in tasks for n in t.EXCLUDE_LAYOUTS}),
            "EXCLUDE_STYLES": sorted({n for t in tasks for n in t.EXCLUDE_STYLES}),
        },
    )
