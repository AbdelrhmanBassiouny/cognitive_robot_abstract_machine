"""
Tests that a run knows its rule engine and that no other one than planned is paid for.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from chained_exceptions import OtherEngineError
from rule_engine import LoadedEngine, PlannedEngine


@pytest.fixture
def engine(tmp_path: Path) -> LoadedEngine:
    """
    :param tmp_path: An empty folder.
    :return: An engine of one file in a repository of its own.
    """
    (tmp_path / "engine.py").write_text("rules = []\n")
    author = ["-c", "user.name=nobody", "-c", "user.email=nobody@example.com"]
    for words in (["init"], ["add", "."], [*author, "commit", "-m", "first"]):
        subprocess.run(["git", *words], cwd=tmp_path, check=True, capture_output=True)
    return LoadedEngine(folder=tmp_path)


def test_the_planned_engine_may_run(engine: LoadedEngine) -> None:
    PlannedEngine(branch="any", commit=engine.commit).check_loaded(engine=engine)


def test_another_version_is_refused(engine: LoadedEngine) -> None:
    planned = PlannedEngine.load()
    with pytest.raises(OtherEngineError) as raised:
        planned.check_loaded(engine=engine)
    assert raised.value.planned == planned.commit
    assert raised.value.running == engine.commit


@pytest.mark.parametrize("name", ["engine.py", "new_file.py"])
def test_a_changed_engine_is_refused(engine: LoadedEngine, name: str) -> None:
    planned = PlannedEngine(branch="any", commit=engine.commit)
    (engine.folder / name).write_text("rules = [1]\n")
    with pytest.raises(OtherEngineError) as raised:
        planned.check_loaded(engine=engine)
    assert len(raised.value.changed_files) == 1
