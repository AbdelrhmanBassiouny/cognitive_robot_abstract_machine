# Can no joint be allowed to store up a push?

Short answer: **for the arm probably yes, for the fingers no.** It needs a count first.

- The robot lost the rack on seed 70 because the *fingers* were limited, not the arm. While the rack is pulled, nobody tells the fingers to squeeze. The push they stored up is the grip. With the limit the weaker finger holds with 4 to 33 N instead of about 50 N, and the bar slips out. The robot then takes hold a second time and presses on the door (534 to 622 N).
- With the limit on the arm only, seed 70 ended well in 2 of 2 runs, with 0 N on the door.
- That is one seed. Before it becomes the general rule: count 10 new seeds of the rack pull with the arm limited and the fingers free, against the same seeds without.
- The fingers need something else first: a grip that is asked for (a force to squeeze with), not one left over from a command. Then the limit would do them no harm.
