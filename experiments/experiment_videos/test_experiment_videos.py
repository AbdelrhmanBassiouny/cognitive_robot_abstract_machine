"""
Checks of the parts every experiment video is made of.

python -m pytest --noconftest experiment_videos/test_experiment_videos.py
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from experiment_videos.exceptions import TextDoesNotFit, VideoOutOfBounds
from experiment_videos.page import Box, Page
from experiment_videos.recording import (
    RecordedAction,
    RecordedMeasurement,
    RunRecording,
)
from experiment_videos.scene_choice import CaseEndings, Ending, SceneRole, SceneRule
from experiment_videos.story import VideoBounds

# %% the scene rule


@pytest.fixture
def scene_rule() -> SceneRule:
    return SceneRule(favoured_method="new", strongest_rival="old", seed=1)


def make_case(*, name: str, task: str, new: Ending, old: Ending) -> CaseEndings:
    """
    :return: A case with the endings of two methods.
    """
    return CaseEndings(
        case_name=name, task_name=task, ending_by_method={"new": new, "old": old}
    )


@pytest.fixture
def cases() -> list[CaseEndings]:
    endings = [
        (Ending.SOLVED, Ending.SOLVED),
        (Ending.DAMAGED, Ending.OPEN),
        (Ending.SOLVED, Ending.DAMAGED),
        (Ending.OPEN, Ending.SOLVED),
    ]
    return [
        make_case(name=f"{task}{number}", task=task, new=new, old=old)
        for task in ("cup", "drawer")
        for number, (new, old) in enumerate(endings * 3)
    ]


def test_every_case_is_in_exactly_one_pool(
    scene_rule: SceneRule, cases: list[CaseEndings]
) -> None:
    for case in cases:
        roles = [
            role
            for role in SceneRole
            if scene_rule.belongs_to_pool(case=case, role=role)
        ]
        assert len(roles) == 1


def test_a_failure_of_the_favoured_method_is_always_drawn(
    scene_rule: SceneRule, cases: list[CaseEndings]
) -> None:
    drawn = {
        scene.role: scene.case_name for scene in scene_rule.choose_scenes(cases=cases)
    }
    failure = next(
        case for case in cases if case.case_name == drawn[SceneRole.TYPICAL_FAILURE]
    )
    assert failure.ending_by_method["new"] is Ending.DAMAGED


def test_success_and_failure_come_from_different_tasks(
    scene_rule: SceneRule, cases: list[CaseEndings]
) -> None:
    tasks = {
        scene.role: scene.task_name for scene in scene_rule.choose_scenes(cases=cases)
    }
    assert tasks[SceneRole.TYPICAL_SUCCESS] != tasks[SceneRole.TYPICAL_FAILURE]


def test_the_order_of_the_cases_does_not_change_the_lot(
    scene_rule: SceneRule, cases: list[CaseEndings]
) -> None:
    assert scene_rule.choose_scenes(cases=cases) == scene_rule.choose_scenes(
        cases=cases[::-1]
    )


# %% text that fits


def test_a_text_too_long_for_its_room_is_refused() -> None:
    with pytest.raises(TextDoesNotFit):
        Page().write(text="many words " * 30, left=0, top=0, room=300)


def test_rows_that_need_more_height_than_the_box_are_refused() -> None:
    with pytest.raises(TextDoesNotFit):
        Page().write_rows(
            text="many words " * 30, box=Box(left=0, top=0, width=300, height=80)
        )


def test_letters_too_small_to_read_are_refused() -> None:
    with pytest.raises(TextDoesNotFit):
        Page().write(text="small", left=0, top=0, size=12)


# %% recordings


def test_a_saved_recording_is_read_back(tmp_path: Path) -> None:
    recording = RunRecording(case_name="cup1", method_name="new")
    recording.seconds.extend([0.0, 0.1])
    recording.positions.extend([[0.0, 0.0], [1.0, 2.0]])
    recording.actions.append(RecordedAction(label="try:", start=0.0, end=0.1))
    recording.measurements.append(
        RecordedMeasurement(second=0.1, measurement_name="height", value=2.0)
    )
    path = tmp_path / "run.npz"
    recording.save(path=path)
    loaded = RunRecording.load(path=path)
    assert loaded.actions == recording.actions
    assert loaded.find_measurement(name="height").value == 2.0
    assert np.array_equal(loaded.positions, recording.positions)
    assert loaded.index_at(second=0.05) == 0


# %% the finished video


@pytest.mark.parametrize("seconds, size", [(119, 1), (241, 1), (180, 33_000_000)])
def test_a_video_out_of_bounds_is_refused(seconds: float, size: int) -> None:
    with pytest.raises(VideoOutOfBounds):
        VideoBounds().check_measures(seconds=seconds, size=size)


def test_a_video_within_bounds_is_accepted() -> None:
    VideoBounds().check_measures(seconds=200, size=20_000_000)
