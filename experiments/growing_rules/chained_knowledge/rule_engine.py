"""
Which version of the rule engine the test uses, and whether that one is running.
"""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from pathlib import Path

from typing_extensions import Self

from chained_exceptions import OtherEngineError
from krrood.entity_query_language import factories


@dataclass(kw_only=True)
class PlannedEngine:
    """
    The version of the rule engine that was chosen before the first paid call.
    """

    branch: str
    """
    Where the version can be found.
    """

    commit: str
    """
    The version.
    """

    @classmethod
    def load(cls, *, path: Path = Path(__file__).parent / "engine.json") -> Self:
        """
        :param path: The file with the choice.
        :return: The version that was chosen.
        """
        return cls(**json.loads(path.read_text()))

    def check_loaded(self, *, engine: LoadedEngine) -> None:
        """
        :param engine: The engine that is running.
        :raises OtherEngineError: When it is not this version, or was changed since.
        """
        if engine.commit != self.commit or engine.changed_files:
            raise OtherEngineError(
                planned=self.commit,
                running=engine.commit,
                changed_files=engine.changed_files,
            )


@dataclass(kw_only=True)
class LoadedEngine:
    """
    The rule engine that this program has imported, from a checkout of its source.
    """

    folder: Path = Path(factories.__file__).parent
    """
    Where its source lies.
    """

    @property
    def commit(self) -> str:
        """
        The version.
        """
        return self._ask_git("rev-parse", "HEAD").strip()

    @property
    def changed_files(self) -> list[str]:
        """
        What differs from that version in the folder, new files included.
        """
        return self._ask_git("status", "--porcelain", "--", ".").splitlines()

    def _ask_git(self, *words: str) -> str:
        """
        :param words: What git is asked.
        :return: What it says about the folder.
        """
        return subprocess.run(
            ["git", *words],
            cwd=self.folder,
            capture_output=True,
            text=True,
            check=True,
        ).stdout
