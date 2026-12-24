"""
What was saved of the many ways a drawn task was left, and what each possible check says
of them.
"""

from __future__ import annotations

import gzip
import json
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path

from situation import EndState, Situation, TaskStates

# %% one house


@dataclass(kw_only=True)
class House:
    """
    One task in one kitchen, with the ways it was left and what every check says of
    them.
    """

    task: str
    """
    The name of the benchmark's class.
    """

    seed: int
    """
    The seed that drew the kitchen and its objects.
    """

    instruction: str
    """
    The benchmark's instruction.
    """

    start: Situation
    """
    The kitchen before anything was done.
    """

    end_states: list[EndState]
    """
    How it was left; their verdicts are those of the published check.
    """

    names: dict[str, str]
    """
    The everyday name of each thing and place, by the benchmark's name.
    """

    check: str
    """
    The source code of the benchmark's own check.
    """

    other_numbers: dict[str, list[bool]] = field(default_factory=dict)
    """
    By the words for a check with another number, what it says of each end state.
    """

    failures: list[str] = field(default_factory=list)
    """
    The ways that could not be made, with the reason.
    """

    @classmethod
    def load(cls, path: Path) -> House:
        """
        :param path: The file :meth:`save` wrote.
        :return: The house.
        """
        data = json.loads(gzip.decompress(path.read_bytes()))
        data["start"] = Situation.from_json(data["start"])
        data["end_states"] = [EndState.from_json(state) for state in data["end_states"]]
        return cls(**data)

    def with_names_of(self, other: House) -> House:
        """
        :param other: Another house of the same task.
        :return: This house, with everything that plays the same part called as it is there, so
            that a goal written for one house can be put to the other.
        """
        new = {word: other.names.get(name, word) for name, word in self.names.items()}
        taken = set(other.names.values())
        for name, word in self.names.items():
            if name not in other.names and word in taken:
                new[word] = f"{word} (another one)"

        def rename(situation: Situation) -> Situation:
            return Situation(
                things=[
                    replace(
                        thing,
                        name=new[thing.name],
                        touching=[new.get(word, word) for word in thing.touching],
                        gap_to={
                            new.get(word, word): gap
                            for word, gap in thing.gap_to.items()
                        },
                        centre_distance_to={
                            new[word]: distance
                            for word, distance in thing.centre_distance_to.items()
                        },
                    )
                    for thing in situation.things
                ],
                places=situation.places,
            )

        return replace(
            self,
            start=rename(self.start),
            end_states=[
                replace(state, situation=rename(state.situation))
                for state in self.end_states
            ],
            names={name: new[word] for name, word in self.names.items()},
        )

    def to_task_states(self) -> TaskStates:
        """
        :return: The kitchen as the methods and :mod:`draw_state` know one.
        """
        return TaskStates(
            task=self.task,
            seed=self.seed,
            instruction=self.instruction,
            start=self.start,
            end_states=self.end_states,
            names=self.names,
            check=self.check,
        )

    def save(self, path: Path) -> None:
        """
        :param path: The file to write.
        """
        path.parent.mkdir(parents=True, exist_ok=True)
        text = json.dumps(asdict(self), ensure_ascii=False)
        path.write_bytes(gzip.compress(text.encode(), mtime=0))
