# A video and slides for an experiment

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
