# Part (b): does the hold bear the pull? Results

2 January 2027. Worked out from the records, no job was run with physics. The forecast is in `PLAN.md`, pushed before.

**Short answer.** The calculation works, but it says *yes* to B as well, and it is right to: the grip is strong enough for the door. B does not fail on the grip. **B's door jams on its own oven**, and the robot then pulls with about 250 N until the fingers slide off. The slip in E with the earlier code was the same: a jammed door. A look at the model before the run finds both.

## What the hold can bear

Each finger presses with at most 70 N, and the friction in the physics is 2. So both pads together bear 280 N along their faces. The pads have no turning friction in this physics, so the limit surface is a plain circle of forces.

| | Needed by the door alone, most | Share of 280 N | The calculation says | What happened |
| --- | --- | --- | --- | --- |
| B, door of 31.9 kg | 170 N | 61 % | yes | slips at 0.38 rad |
| E, 6.8 kg | 37 N | 13 % | yes | holds, to 0.98 rad |
| G, 7.3 kg | 43 N | 15 % | yes | holds, door open |

"Needed" is worked out before the pull, from weight, spring, damping, friction and inertia of the door, at the speed of the run and with 0.2 s to get up to speed. Friction would have to be below 1.2 for B to slip by itself, and below about 0.3 for E and G.

## Where the 250 N come from

The force between fingers and handle, along the handle's path, just before the slip:

| | Door needs | Recorded | From |
| --- | --- | --- | --- |
| B, until 0.26 rad | -35 to 63 N | -13 to 83 N | |
| B, from 0.30 rad | -50 to -74 N, it would fall open by itself | +200 to +246 N | 0.30 rad |
| E, earlier code, until 0.13 rad | -4 to 17 N | 0 to 23 N | |
| E, earlier code, from 0.15 rad | -6 to -11 N | +100 to +262 N | 0.15 rad |
| E and G, this code, while moving | -42 to 22 N | much the same | never |

So something holds the door back from that angle on, and it is not the robot. I moved each door through its angles in the compiled model, without any physics step, and listed what it touches, leaving out loose things:

| | The door touches its own oven | The recorded force jumps at |
| --- | --- | --- |
| B | from 0.28 to 0.57 rad, both front walls, 0.2 mm deep | 0.30 rad |
| E, earlier code | from 0.13 to 0.91 rad, up to 1.3 mm | 0.15 rad |
| E, G and also A, C, D, H, I, this code | nowhere | never, in E and G |
| F, J | from 0 to 0.15 rad, 0.1 and 0.2 mm | not looked at |

- After the hand has slid off in B, the heavy door does not fall. It creeps from 0.38 to 0.43 rad in 6 s. That is a very stiff door.
- E was held by collision pieces that we had added to the door. #783 took them away, and E no longer slips.
- In B the touching shapes are RoboCasa's own, and the door is just as stiff in RoboCasa's own program: see `OWN_DOOR_RESULTS.md`. Pulled slowly it opens: see `SLOW_PULL_RESULTS.md`.

## Corrections

- "In B the grip on the flat handle is the reason" and "in E the slip comes first", in `one_plan_runs/CAUSE_RESULTS.md`, are wrong about the cause. The fingers do slide off, but because the door is too stiff at that speed. Fastening the hand hid that: it let the robot pull harder than friction allows.
- The flat handle as such is not the problem in these two.

## Forecast

| Question | Forecast | Result |
| --- | --- | --- |
| Door alone says no to B | 25 % | no, it says yes |
| Door alone says yes to E and G | 80 % | yes |
| Door alone right for all three | 20 % | no |
| The record shows B over the limit just before the slip | 70 % | yes, from 0.30 rad on both or one pad at 100 % |
| The record shows E and G inside it | 60 % | yes while moving: E never at the limit, G 4 % of the time, for moments |
| The pull in B is more than twice what the door needs | 75 % | yes: about 250 N against the other way |

I had expected the missing piece to be how the robot pulls. It was wrong: the robot pulls as it should until the door rubs, but too fast for a door that gets stiffer with speed.

## What this means for learning

B and E are no case for learning either. Both could be known before: by the hold calculation together with the look at what the door touches. But touching alone is no sure sign: J touches by 0.2 mm at the start and its door opens fully.

**Limits.** One run per kitchen. The friction of 2 is a number of this simulation; real fingers on metal have far less, and with 0.5 the heavy door of B would be too much for this grip. The model check uses the doors only, without loose things in the oven.
