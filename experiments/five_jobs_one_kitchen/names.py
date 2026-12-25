"""
The names things have in the shared kitchen. Needs no simulator.
"""

from __future__ import annotations

# %% names


class SharedName(str):
    """
    The name a thing has in the shared kitchen: the job's, then the task's own.
    """

    @classmethod
    def join(cls, *, job: str, name: str) -> SharedName:
        """
        :param job: The benchmark's class.
        :param name: The task's own name of the thing.
        :return: The name in the shared kitchen.
        """
        return cls(f"{job}__{name}")

    @property
    def job(self) -> str:
        """
        :return: The task the thing came with.
        """
        return self.split("__", 1)[0]

    @property
    def own(self) -> str:
        """
        :return: What the task calls the thing.
        """
        return self.split("__", 1)[1]


def rename_things(*, config: dict, job: str) -> dict:
    """
    :param config: How a task describes one of its things.
    :param job: The task.
    :return: The same description with the names of the shared kitchen.
    """
    renamed = {**config, "name": SharedName.join(job=job, name=config["name"])}
    placement = dict(renamed.get("placement") or {})
    for key in ("reuse_region_from", "ref_obj", "object", "anchor_to"):
        if placement.get(key) is not None:
            placement[key] = SharedName.join(job=job, name=placement[key])
    arguments = placement.get("sample_args")
    if arguments and "reference" in arguments:
        reference = SharedName.join(job=job, name=arguments["reference"])
        placement["sample_args"] = {**arguments, "reference": reference}
    return {**renamed, "placement": placement}
