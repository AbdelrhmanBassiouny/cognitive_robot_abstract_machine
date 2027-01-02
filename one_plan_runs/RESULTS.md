# One plan for the door and the rack: results

2 January 2027. The plan and the forecast are in `PLAN.md`, pushed before the runs.

**Short answer.** In the model the robot finds a way in A, G, H and I with the door fully open, and in D when the door is opened 84 %. It finds none in C and F. Two of the failed kitchens, H and I, were run once with physics. **Both failed:** the door stopped about 70 % open and the rack was never reached. With the fixed way the same doors came to 94 %.

**Corrected the same day.** The arm ran into the robot's own base, see `CAUSE_RESULTS.md`. The model does not check the robot against itself. All ways of H and six of the eight in I go through the robot's own body, and the other two of I have the hand inside the oven. So H and I have no real way so far.

## In the model only

A way is found only in the model here. Distances are measured from outside on the recorded movement; a minus means one body is inside the other. Hand and handle, and hand and rack, are left out. **The distances are between robot and kitchen only, not between the robot and itself.** Time is computing time of the tries until the first way, with two or three runs at once.

| Kitchen | Door | Tries | Ways | First way | Time to it | Best way: smallest distance |
| --- | --- | --- | --- | --- | --- | --- |
| A | full | 449 | 8 | no. 47 | see below | no. 132: 2.0 mm, arm to oven |
| A | 84 % | 306 | 8 | no. 23 | 100 s | no. 241: -0.4 mm, hand to door |
| C | full | 593 | 0 | | | |
| C | 60 % | 303, stopped early | 0 | | | |
| D | full | 851 | 0 | | | |
| D | 84 % | 264 | 8 | no. 40 | 104 s | every way: -16 mm, hand into door |
| F | full | 511 | 0 | | | |
| F | 96 % | 155, stopped early | 0 | | | |
| G | full | 126 | 8 | no. 3 | 21 s | no. 79: -0.2 mm, hand to door |
| H | full | 196 | 8 | no. 57 | 133 s | no. 141: 3.5 mm, hand to door |
| I | full | 438 | 8 | no. 4 | 18 s | no. 51: -1.7 mm, hand to door |

G already works with the fixed way, so it is not a failed kitchen. It was tried in the same manner.

**Which ways.** 31 of the 32 ways with a fully open door use the front hold turned 30 to 60 degrees, so that the hand comes from higher up. Holds from above, from below and from behind never opened a door.

**What stopped the tries where nothing was found**

- **C:** the turned holds open the door fully, but the hand cannot back out, or the hand or arm touches something. At 60 % the door works and the rack is not reached.
- **F:** the turned holds open the door fully; then the rack fails, or the hand does not reach the handle.
- **D, fully open:** the door mostly stops just short of fully open; where it opens, the hand mostly cannot back out of the handle. At 84 % both work.

## Once with physics

| Kitchen | Way | Smallest distance in the model | Door opened | Rack | Ended after |
| --- | --- | --- | --- | --- | --- |
| H | no. 141 | 3.5 mm | 70 % at the end, 76 % at most | not reached | 22 s |
| I | no. 51 | -1.7 mm | 69 % at the end, 78 % at most | not reached | 23 s |

- Both stop with "no progress" while pulling the door down.
- In both the second arm joint is at its limit. It is in the model too, and there the door goes on opening.
- In the model the hand stays on the handle whatever happens. With physics only the fingers hold it. I first gave that as the likely reason. It is wrong: with the hand fastened to the handle both doors stop at the same place (`CAUSE_RESULTS.md`).
- In I the hand also pressed on the door with up to 216 N while taking the handle. That is the place where the model has the hand 1.7 mm inside the door.
- No loose thing was damaged.

## What the trial lacks

- The robot's own body: it lets the arm go through the robot's own base, up to 110 mm deep. This is what stopped both physics runs.
- Weight, friction and giving way: a hand that holds only by its fingers.
- A distance. It says yes or no, so a way with the hand 16 mm inside the door counts as well as one with 3.5 mm of room. It also lets the hand go into door and walls while it takes the handle (H: 25 mm into a wall).
- The rack does not come along, and the base does not drive, it is placed.
- It does not see that a joint at its limit leaves no room.
- Its "no" is not always right either: in the old kitchen it rejects the present way, which works.
- One try in A took 45 minutes instead of a few seconds. The cause was not looked for.

## Forecast against outcome

| Kitchen | Round 1 | Came true | Round 2 | Came true |
| --- | --- | --- | --- | --- |
| A | 70 % | yes | 75 % | yes |
| C | 45 % | no | 80 % | no, run cut short |
| D | 70 % | no | 75 % | yes |
| F | 30 % | no | 35 % | no, run cut short |
| G | 75 % | yes | 80 % | not run |
| H | 30 % | yes | 55 % | not run |
| I | 30 % | yes | 55 % | not run |

With physics the door was forecast to go down with 65 % in H and 60 % in I, both jobs with 40 % and 35 %. None of it happened.

## Not as planned

- The batch was stopped by a time limit of the tool. C 60 % and F 96 % ended early, D with the door fully open near its end. Round 2 was not run for G, H and I, where round 1 had already found ways.
- Kitchen A was stopped by the one slow try after 46 tries and went on from there in a second run. Its first way is the second try of that run, 16 s in.
- A's ways were found after H and I had been chosen for physics. A was not run with physics, because only two runs were asked for.
- `PLAN.md` says round 2 leaves at least 1 cm of room. For F it is 0.9 cm.
- The physics runs let the rack action take hold twice; the model allowed one pull. It never came to that.

## Files

`records/tries.jsonl.gz` holds every try, `records/physics/` both physics runs, `helpers/` the scripts.
