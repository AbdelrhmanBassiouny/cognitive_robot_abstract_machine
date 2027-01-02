# Why the same task and seed can give another food

**Cause:** one line in RoboCasa. `robocasa/models/fixtures/counter.py`, line 813, removes double counter tops with
`list(set(valid_geoms))`. The members are XML elements, so their order follows their place in memory, which changes from
start to start. RoboCasa then draws one counter top from that list with our seed: the same number, another counter top. If
nothing fits there, RoboCasa starts over with the next random numbers, and then the food is another one too.

It only matters where that list holds more than one counter top. Python's hash seed does not help: the order does not depend
on it. Old and new code do not matter either.

**Proof:** counter to sink, seed 0. In the order RoboCasa found the tops it gives the can, in the reverse order the pear, the
same two foods as in the earlier runs. In 24 plain starts on four seeds, two seeds gave different scenes.

## Who is hit (composed only, no physics, 394 starts)

| | |
| --- | --- |
| Oven chain and food job | **No.** Seeds 223 to 232, three starts each, from both checkouts, 120 starts: food, size, pose, robot start and the state of the random generator are the same each time. There is only one counter top to draw from. Seeds 200 to 222, both orders: the same |
| Hit in the first kitchen, seed 0 | counter to sink, sink to plate, water on, water off, turn the spout |
| Not hit there | the other 53 of the 58 tasks |
| Sink tasks in layouts 4 and 7 | water on, water off and the spout are hit: things beside the sink change sides. The temperature task is not |
| Sink tasks in layout 14 | not hit |

The robot's start was the same in layouts 4, 7 and 14. In the first kitchen the spout task gives two places, 20 cm apart
(corrected later).

## What we can pin from our side, without changing RoboCasa

1. **Sort the regions by where they are**, where we build the environment. Tried in memory on eight kitchens: both orders then
   give the same scene, and the oven kitchen stays as it was (`records/pinned.jsonl`).
2. **Write the food's model, size and pose into every run record**, and refuse to compare two runs where they differ.
3. RoboCasa can also build a scene again from its episode metadata (`set_ep_meta`). Read, not tried.

## A second thing: the same kitchen does not give the same run

The stored food runs on seeds 200 to 209 were done twice with each code. 18 of 20 pairs differ. The door is always the same
to the hundredth of a second; the pairs part in the second job, pulling the rack out. Mostly the end is the same, but seed
200 was done once and not done once, with the old code and with the new. In six of the 20 pairs the food job or the rack
pull fails in another way.

This is not the kitchen. I do not know the cause; finding it needs physics runs.

## Which earlier counts are affected

- **Not by the kitchen:** all food job and oven chain counts.
- **But one run per seed is a noisy count:** 4 against 6 (seeds 223 to 232), 1 against 1 (213 to 222), 9 of 12.
- **Hit by the kitchen:** in the sink table of #768, water on, water off and the spout in layouts 4 and 7. That is 24 of the 64
  runs on each side, 10 done before and 18 now. Things beside the sink may have stood on the other side. Both sides were hit
  alike, by chance, so it adds noise and favours none. The other 40 runs on each side, 2 done before and 6 now, are not hit.
- **Shared changes, 20 runs:** counter to sink is not comparable, as said. Sink to plate is hit too: the food was the same in
  both runs, where the plate stood was not recorded. The other tasks are not hit.
