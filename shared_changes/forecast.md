# Do the two shared changes break another job? Written before the runs

Two of the food repairs reach past the food job: the touch rule of #775 (shared lowering step) and the width measure of
#774 (shared, also in coraplex). Old code `ff90c9593`, new code `6287a4946`.

## By reading and measuring

- **Touch rule.** It acts only where the old code raised `NothingTouched` although a touch had ended the lowering. So it
  can turn an error into going on, and nothing else. Users besides the food job: dropping onto the plate
  (`PickPlaceSinkToCounter`) and `PutIntoAFixtureFromAboveAction`, which only its own tests use.
- **Width.** The new width is never larger than the old one. They are equal where the grasp lies square to the object's
  box, and for a box at any angle. Measured on seed 0 of 58 kitchen tasks with the Panda (`records/widths.jsonl`).

## Where the width can change a run

- Another first grasp, or a grasp where there was none: `PickPlaceCounterToStandMixer`, `PickPlaceCounterToToasterOven`,
  `PickPlaceCounterToStove`, `PickPlaceFridgeShelfToDrawer`, `PackDessert`.
- More grasps behind the same first one: `PickPlaceCounterToSink`, `PickPlaceFridgeDrawerToShelf`,
  `PickPlaceToasterOvenToCounter`.
- Only a narrower closing, in physics: the other pick-ups.

## Runs

In physics, with the Panda, once old and once new each: the five of the first group, `PickPlaceCounterToSink`,
`PickPlaceCounterToDrawer` (closes 10 mm narrower) on seed 0, and `PickPlaceSinkToCounter` on seeds 0 and 1 for the touch
rule. That is 18 runs. Two are kept for repeating a pair that got worse.

## What counts as broken

- A job done with the old code is not done with the new one, and the two runs part at a grasp, a closing width or a touch
  check that one of the changes altered.
- Or: both fail, but the new code gets less far, for the same reason.
- Or: the new touch rule lets a run go on although the object is not at the plate.

If both fail before any changed step, the run says nothing, and I say so.

## Forecast

No job gets worse. One or two of the first group get further than before. Most of these jobs are not done in physics with
either code, as they were written for a robot that only moves without physics.

# After the 18 runs, before the two kept for repeating

No pair was done, old or new, so nothing needs repeating. But with the new code every pick-up that closed on the food ended
in "violated collision constraints" between fingers and food. With the old code the hand closed once, too wide, lifted
nothing and raised no such error. So the question is whether gripping food makes this error in the old code too.

The two runs left: old code, seed 0, `PickPlaceCounterToCabinet` and `PickPlaceCounterToMicrowave`, where the old width is
within 1 mm of the new one. If the error comes there too once the fingers press, it was there before. If the food is lifted
without it, the new width may cause it.
