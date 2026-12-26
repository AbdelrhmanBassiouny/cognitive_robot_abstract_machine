"""
Checks of the way an experiment is told from its record, with made-up records.

python -m pytest --noconftest experiment_videos/test_experiment_telling.py
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from krrollywood.deck.elements import TextFrame
from typing_extensions import Any

from experiment_videos.drafting import RecordDraft
from experiment_videos.evidence import NumberCheck
from experiment_videos.exceptions import (
    ExperimentNotRecorded,
    NumbersWithoutSource,
    PartMissing,
)
from experiment_videos.record import ExperimentRecords, RecordFile
from experiment_videos.search_trace import SearchTrace
from experiment_videos.telling import Part, SpokenDifference

# %% made-up records


def make_experiment(*, identifier: str) -> dict[str, Any]:
    """
    :return: A made-up experiment as it is saved.
    """
    return {
        "id": identifier,
        "data": {
            "title": "Which cup is lighter",
            "question": "Can the robot tell the lighter cup?",
            "compared": ["weighing", "guessing"],
            "verdict": "Weighing found it in 9 of 10 tries.",
            "limits": "Only two cups.",
            "potential": "It could work for bowls.",
            "next": "Try bowls.",
            "judged": "no",
            "recounted": "yes",
            "url": f"https://example.org/{identifier}",
        },
    }


@pytest.fixture
def record_folder(tmp_path: Path) -> Path:
    """
    :return: A folder with made-up records.
    """
    documents = {
        RecordFile.EXPERIMENTS: [
            make_experiment(identifier="cups"),
            make_experiment(identifier="plates"),
        ],
        RecordFile.PROBLEMS: [
            {"data": {"title": "The cup slips", "foundIn": ["cups"]}},
            {"data": {"title": "The plate breaks", "foundIn": ["plates"]}},
        ],
        RecordFile.INSIGHTS: [
            {"data": {"title": "Lift slowly", "url": "https://example.org/cups"}},
            {"data": {"title": "From nowhere"}},
        ],
    }
    for file, contents in documents.items():
        (tmp_path / file).write_text("\n".join(map(json.dumps, contents)))
    return tmp_path


@pytest.fixture
def cup_draft(record_folder: Path) -> RecordDraft:
    """
    :return: The draft of one made-up experiment.
    """
    return RecordDraft(
        record=ExperimentRecords(folder=record_folder).find(identifier="cups"),
        sources=[record_folder / file for file in RecordFile],
    )


# %% reading the records


def test_an_experiment_has_only_its_own_problems_and_insights(
    record_folder: Path,
) -> None:
    """
    Problems belong by identifier, insights by address.
    """
    cups = ExperimentRecords(folder=record_folder).find(identifier="cups")
    assert [problem.title for problem in cups.problems] == ["The cup slips"]
    assert [insight.title for insight in cups.insights] == ["Lift slowly"]


def test_an_unknown_experiment_is_refused(record_folder: Path) -> None:
    """
    An identifier that is not recorded raises.
    """
    with pytest.raises(ExperimentNotRecorded):
        ExperimentRecords(folder=record_folder).find(identifier="spoons")


# %% numbers and their sources


@pytest.fixture
def number_check(tmp_path: Path) -> NumberCheck:
    """
    :return: A check with one source and one explained number.
    """
    source = tmp_path / "report.md"
    source.write_text("It tried 51,182 changes in 3.80 s.")
    return NumberCheck(sources=[source], explained_numbers={"70": "10 + 60"})


def test_numbers_of_a_source_pass_in_another_spelling(
    number_check: NumberCheck,
) -> None:
    """
    Separators and trailing zeros make no difference.
    """
    number_check.check(texts=["51182 changes in 3.8 s, about 70 minutes"])


def test_a_number_in_no_source_is_refused(number_check: NumberCheck) -> None:
    """
    Only the number without a source is named.
    """
    with pytest.raises(NumbersWithoutSource) as refusal:
        number_check.check(texts=["3.8 s", "51,183 changes"])
    assert len(refusal.value.numbers) == 1


# %% the nine parts


def test_a_draft_has_every_part_and_passes_its_checks(cup_draft: RecordDraft) -> None:
    """
    The parts stand in the order every video has.
    """
    telling = cup_draft.tell()
    telling.check()
    assert list(telling.chapters) == list(Part)


@pytest.mark.parametrize(
    "part", [Part.QUESTION, Part.WHAT_RAN, Part.RECOMMENDATIONS, Part.OWNER_TASKS]
)
def test_a_draft_says_what_no_record_holds(cup_draft: RecordDraft, part: Part) -> None:
    """
    A gap is told, not filled.
    """
    [chapter] = cup_draft.tell().chapters[part]
    assert "The record" in chapter.lines[-1].written


def test_a_telling_without_a_part_is_refused(cup_draft: RecordDraft) -> None:
    """
    An empty part is refused.
    """
    telling = cup_draft.tell()
    telling.chapters[Part.PROBLEMS] = []
    with pytest.raises(PartMissing):
        telling.check()


def test_a_draft_says_what_its_subtitles_say(cup_draft: RecordDraft) -> None:
    """
    The voice is given the words of the subtitles.
    """
    chapters = [
        chapter for part in cup_draft.tell().chapters.values() for chapter in part
    ]
    assert SpokenDifference.find_all(chapters=chapters) == []


def test_a_slide_holds_the_remark_and_subtitle_of_the_video(
    cup_draft: RecordDraft, tmp_path: Path
) -> None:
    """
    What qualifies a picture must not be left out of the slides.
    """
    [chapter] = cup_draft.tell().chapters[Part.RESULT]
    chapter.badge = Part.RESULT
    slide = chapter.make_slide(picture_path=tmp_path / "picture.png")
    texts = [
        paragraph.text
        for item in slide.items
        if isinstance(item, TextFrame)
        for paragraph in item.paragraphs
    ]
    assert texts == [f"{Part.RESULT} · {chapter.subtitle}"]


# %% a saved search


def test_the_plan_is_followed_back_from_the_goal(tmp_path: Path) -> None:
    """
    States beside the way to the goal are left out.
    """

    def make_state(*, previous: int | None, reaches_goal: bool) -> dict[str, Any]:
        """
        :return: A made-up state.
        """
        return {
            "robot_room": 0,
            "box_rooms": [0],
            "steps": 0,
            "previous": previous,
            "reaches_goal": reaches_goal,
        }

    saved = {
        "seed": 1,
        "weights": [1],
        "load_limit": 1,
        "goal_rooms": [[0, 1]],
        "state_changes": 4,
        "states_until_goal": 4,
        "plan": [],
        "states": [
            make_state(previous=None, reaches_goal=False),
            make_state(previous=0, reaches_goal=False),
            make_state(previous=0, reaches_goal=False),
            make_state(previous=2, reaches_goal=True),
        ],
    }
    path = tmp_path / "search.json"
    path.write_text(json.dumps(saved))
    assert SearchTrace.read_from(path=path).plan_numbers == [0, 2, 3]
