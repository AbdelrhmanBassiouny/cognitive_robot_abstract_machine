# A video and slides for an experiment

## Any experiment, from its record

Every video has the same nine parts, in this order: the question, what ran, what came out, what we learned, problems
found, possible next steps, potential, recommendations, tasks for the owner. What a record does not cover is said to
be missing.

What is said about one experiment is a *telling*: a Python file that binds `telling` to an `ExperimentTelling`
(`telling.py`). **This repository is public and the records are not. Keep tellings, records, videos and slides outside
it.** From `experiments`, with the programs named below:

    export PYTHONPATH=$PWD
    python -m experiment_videos.make <telling.py> --output <a folder outside git> --without-video
    python -m experiment_videos.make <telling.py> --output <a folder outside git>
    python -m pytest --noconftest experiment_videos

The first command draws every chapter and the slides in seconds, to look at before the slow voice and video are made. A telling is
refused when a part is left out, when a text does not fit, or when a number stands in none of its sources and is not
explained. The check of numbers cannot see a right number told about the wrong thing; a person has to read for that.

* `record.py`: reads the records, saved as one JSON document in each line.
* `drafting.py`: a first telling from the record alone. Records hold no reason why a question matters, no worked
  example, no recommendation and no task, so a draft says so in four parts and needs a person before it is shown.
* `evidence.py`: the check of numbers.
* `moving.py`: real footage beside its steps, and a search drawn state by state.
* `search_trace.py`, `worked_examples/`: a small real problem, run again and saved so that it can be drawn. The rule
  that picks the problem is in the program.

## Which runs are shown (written and pushed before any case was drawn)

A program picks the cases (`scene_choice.py`), nobody picks them by hand. Every counted case is in exactly one
of three pools, by what the favoured method and its strongest rival did with it. One case is drawn by lot from
each pool:

1. *Typical success*: both solved it.
2. *Typical failure*: neither solved it. So a failure of the favoured method is always shown. It comes from
   another task than the typical success where there is one, so that more than one task is seen.
3. *Methods differ*: only one of the two solved it.

The lot of a case is the hash of seed, role and case name; the smallest is drawn. If a case drawn does not
replay exactly as it was counted, it is not shown as a counted run, the next smallest lot takes its place, and the
video says so. The problem at the start of the video is the failed first try of the case where the methods
differ, so it is not picked either.

**For the first video, costly tries:** favoured method *source given*, strongest rival *order by symptom*, one
try left, orders tuned for solving, all 212 counted cases, seed 3001 (the seed the counted cases were drawn
with, so it was not picked for its scenes). Beside these two the video shows *worthwhile tests, then repair*, the
robot that looks for the source itself, on the same cases.

This rule was written after the results of costly tries were known, because the experiment was finished before
videos were planned. It was written before looking at which cases it draws. Two cases described in the README of
costly tries were known by then; they get no special place. Later experiments write their rule before their runs.

## What is where

* `scene_choice.py`: the rule that draws the cases.
* `recording.py`: a run as it is drawn: joint positions, sensor values, measured values, actions, with times.
* `film.py`: one or more runs beside each other with their rule, sensors and ending, at a stated speed.
* `figures.py`: cards, bars of endings, curves over all cases, leads with likely ranges.
* `page.py`: draws text and refuses it when it does not fit or is too small to read.
* `story.py`: chapters that become the video, its transcript and the slides. A video shorter than 2 or longer than
  4 minutes, or larger than 32 MB, is refused.

Everything about one experiment is in its own folder. For costly tries that is `costly_tries/video`: `replay.py`
(simulates a counted run again), `look.py` (how the robot is drawn), `words.py` (plain words for its names),
`measures.py` (every number, counted from the results), `panels.py` (the rule behind each action), `story.py` (what is
said and shown) and `make.py` (the command).

## Make the video and slides of costly tries

Python 3.12 with `krrollywood` (video, voice and slides), `mujoco` 3.x, Pillow and pytest; the font Inter
(`fonts-inter`), `ffmpeg` and `espeak-ng`. The shapes of the arm are the folder `universal_robots_ur10e` of MuJoCo
Menagerie (BSD-3-Clause). They are not copied here. From `experiments`:

    export MUJOCO_GL=egl PYTHONPATH=$PWD:$PWD/costly_tries
    python -m costly_tries.video.make --menagerie <universal_robots_ur10e> --output <a folder outside git>
    python -m pytest --noconftest experiment_videos/test_experiment_videos.py
    python -m pytest --noconftest costly_tries/video/test_video.py

The command writes `video.mp4`, `transcript.txt`, `slides.pptx`, `slides.pdf` and the pictures of the slides. The
tests check that the scenes are the ones the rule draws, that each shown run equals the counted one in every
measured value, that the rule on the screen is the one behind the saved action, and that every number shown or said is
the one in the result files.

## What an experiment must save for its video

1. For each counted case, the seed or the whole start state, so that it can be simulated again. If a run cannot be
   repeated exactly (a real robot, a learned policy on a graphics card), the joint positions, object poses and sensor
   values during the run, at least 25 times a second, or camera pictures.
2. For each decision: when it was made, what the method saw, what it chose, and the name of the rule, note or stored
   case behind it. Methods that learn also save their memory after each case.
3. For each run a report with every measured value, the ending, its cause and its time. The replay is compared with it.
4. The tuned rules and limits, and the versions of all programs.
5. The scene rule and its seed, committed before the runs.
6. The results as files a program can count, for every method on the same cases.
