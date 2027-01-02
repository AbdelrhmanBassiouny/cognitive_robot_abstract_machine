# Three kitchens whose oven has a box handle: plan and forecast

Written and pushed before the runs, 2 January 2027.

**Question:** with the handle now found, where does the whole job break next in the three kitchens that ended at once before (B, E, J of `experiment/other-kitchens`)?

**Code:** `experiment/whole-oven-with-all-repairs` (83386d8a3a), plus #779 (same order of collision pairs in every run) and #781 (box handles). Nothing else changed, no number tuned.

**Runs:** one each, the first seeds of those kitchens: B 4:13 seed 401, E 31:10 seed 404, J 35:20 seed 409. Same jobs and settings as before. Nothing is repaired, whatever happens. One run each says where that run broke, not how often.

**Known before the runs, by composing only:** on all 21 ovens the code finds the same bar that RoboCasa names as the handle (`records/handles_of_21_ovens.jsonl`).

## Forecast

Height of the handle once the door is fully down, worked out from hinge height and door length. F, H and I, which stopped short, were at 0.60 to 0.63 m. For E and J I took the height of other kitchens with the same oven, less 0.3 m.

| | open handle at about | next break | how sure |
| --- | --- | --- | --- |
| B | 0.90 m | The door opens (the 32 kg do not matter). Then the rack: the hand goes for the middle of a plate, inside the oven, and does not get hold of it. | 65 % |
| E | 0.60 m | The door stops some percent short, like F, H and I. | 65 % |
| J | 0.72 m | The door opens, then the rack, as B. | 45 %; else the door stops short, 35 % |

Whole jobs: 0 of 3. None is expected to fail for a reason the robot's model does not show.

**Shows me wrong:** a hand that cannot hold a found box handle (then finding it was not the whole repair), or a plate rack that comes out.
