# Two repairs: plan and forecasts, written before the runs (2027-01-02)

## 1. Bounded set points of the fingers

Food job alone, door open and rack out from the start, seeds 200 and 208, committed code with the option on and off.

- Forecast: on, 200 and 208 get past the opening of the hand. Off, at least one stops with a finger at its limit.
- For the repair: at least one seed stops at the opening with it off and none with it on.
- Against: a seed with it on stops at the opening.
- No answer: neither stops at the opening with it off.

## 2. Why did the same bound on the arm's joints go wrong on seed 70?

Written before the runs. What the old record shows: the first pull ended 14 mm short. Only then did the robot take hold of the bar a second time, with the rack out, and came down on the open door with 437 to 594 N. The lift pushed it down. The lift was the only servo of hand and arm without the bound.

Rack out alone, the code of the draft, eight runs (ten allowed): seed 70 two times each with the bound on the fingers only, on fingers and arm, on fingers, arm and lift; seeds 72 and 75 once with fingers and arm.

- Guess 1, "the bound makes the pull too weak, so it stops short, and the second hold does the harm": for = with the arm bounded the rack stops short of 0.312 m on seed 70 both times and never with the fingers only, and every press above 300 N on the door falls in a second hold. Against = a press above 300 N on the door without a second hold.
- Guess 2, "it was chance": for = with the arm bounded at least one of the two runs of seed 70 ends well.
- Guess 3, "the lift does the pressing": for = with the lift bounded too, a second hold presses clearly less on the door. Against = it presses as much. No answer = no second hold.
- Forecast: chance. I expect one of two bad ones at most, and the lift to press as hard with the bound as without, as a bounded servo still gives its full force.

## 3. A place to stand for the rack pull

Written before the runs. The pull now drives to the best stand in front of the rack's front bar first, the way the push does. No number was added. Nothing is moved by hand.

- **Chain of two:** door open, rack out, back to the start posture between them, seeds 40, 42, 43, 44, 49 and 100 to 109, once each. Before: 0 of 15 (counted on 31 December, same seeds).
- **Rack out alone:** seeds 70 to 79, once each, to see what the new stand costs where the old place was good. Before, with the code of the earlier draft: see `arm_that_gives_way_runs`.
- Written down: RoboCasa's check, error, hardest press on door and rack.
- For: at least 12 of 15 racks come out in the chain. That is the count that setting the base back by hand was held to (13 of 15).
- Against: 7 or fewer. Between: it helps, but something else is still wrong there, and I look at each failure.
- Also against: rack out alone loses more than one seed.
- Forecast: 12 of 15 in the chain, 9 or 10 of 10 alone. I fear the drive round the open door most.

## 1b. The first form of the bound made the grip weak

Written 2 January after eight runs of step 2 and before any run of the new form.

Seen: with the bound on the fingers *only* seed 70 lost the bar and then pressed 622 N on the door. During the pull the weaker finger held with 4 to 11 N on average in all six runs with the bound, and with 48 to 55 N in the eight runs without it. So the fault of seed 70 sits in the fingers, not in the arm.

Why: the set point was kept near the finger at every tick, also while nothing was commanded. When the bar pushed a finger away, the set point went along, and the finger no longer pushed back.

New form: only a *command* is limited. A command never takes the set point further ahead than the servo can use. A finger that is pushed away keeps its set point and comes back.

- Runs: rack out alone with the new form on the fingers, seeds 70 (twice), 72, 75, 120, 121. Food alone with it, seeds 200 and 208.
- For: no rack run loses the bar or presses more than 300 N on the door in a second hold, the weaker finger holds with at least 35 N on average, and both food runs get past the opening of the hand.
- Against: a weaker finger below 20 N on average, or a food run that stops at the opening of the hand.
- Forecast: 45 N, all six racks out, both food runs done.
- Last two runs of step 2: seed 70 twice with the *old* form on the arm only and the fingers free. If the arm's bound is harmless, both end well. I expect both to end well.

## 1c. The bound only while the food is moved

Written before the runs. The new form failed its own rule: on seeds 70 and 75 the rack was lost, the weaker finger held 11 N. So the bound is now switched on only for the food job and off again after it. It also drops a push stored up in an earlier job. The rack pull runs as before this work.

- Runs: food alone, seeds 200 and 208, once more with the committed code. The chains of step 3 show the rack pull.
- For: both get past the opening of the hand. Against: one stops there.

## 3b. Which stand?

Written after the first six chains and before the next runs. The first form of the repair, the best stand facing the *middle* of the bar, failed its own rule: 1 rack of 6 came out, and that one with an error. The robot stood in front of the oven and gripped the left end of the bar, which then lay straight ahead of its middle, not of its right shoulder. The forearm hit the oven's front, and the hand missed the bar. The pull that works stands 0.78 m to the right, beside the open door, and grips the right end.

The stand finder is made to have the point that is *gripped* ahead of the right shoulder. So I try, on seeds 100 and 40, door open then rack out:

- `right_end`: face the grasp point at the right end of the bar
- `left_end`: face the grasp point at the left end
- `back_to_start`: drive back to where the run started, the place that is known to work
- `right_end_far`: as `right_end`, but the free stand that is furthest to the right

Rule: a stand is taken into the 15 seeds if both seeds end well with less than 300 N on anything but the rack. If several do, the one with the smallest press. If only `back_to_start` does, I say so; it is a place that fits by luck, as the run does not choose it for the rack.

Forecast: `right_end` works, `left_end` fails at the forearm as before, `back_to_start` works.

## 3c. The rule for the stand, and the count

Written before the runs. `back_to_start` and `right_end_far` ended well on both seeds (most on the door: 108 and 81 N, 132 and 40 N). `right_end` and `left_end` failed on both. The stands that work are *beside* the way the rack comes out, the others are *in front of* it, over the let-down door.

So the rule in the code is: among the clear stands facing either end of the bar, take those where the base is not in the way of the rack, and of them the one nearest to the end it reaches for. It has no number of its own. On seeds 100, 40 and 42 it gives x 1.453, y -1.32, yaw 1.97. This is 0.10 m from `right_end_far` and was never run before.

- Runs: door open then rack out, seeds 100 to 109, 40, 42, 43, 44, 49. Then the rack alone, seeds 70 to 79, which worked before this change.
- For: both jobs accomplished without error in 12 or more of 15, and at most one of the ten lost alone. Against: 7 or fewer of 15. Between: I report the count and the cause, and do not call it repaired.
- Forecast: 13 of 15, and 9 of 10 alone.
