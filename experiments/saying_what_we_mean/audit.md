# Twenty checks read beside their instructions

The tasks were drawn by lot (seed 20261224) from the 352 task classes that carry a check of their own. A language model read
them, not a person. Where the last column says so, the finding was then shown with a real end state in the simulator, so it does not
rest on reading alone.

- **Wrong**: the check measures something else than the instruction asks for.
- **Incomplete**: it leaves out something the instruction says in words.
- **Stricter**: it refuses something the instruction allows, or draws a line at a number the instruction does not mention.
- **History**: no end state is enough, the check counts what happened on the way.
- **Fits**: no difference in what the instruction says.

**Count: 1 wrong, 4 incomplete, 2 stricter, 2 need history, 11 fit** (one of these doubtful). So 7 of 20, about one in three, do not say what the
instruction says. With 20 drawn, the true share lies likely between 18 % and 57 % (95 % range, Wilson).

A second language model, the judge, read them too (`judge_report.md`). It found three of the "incomplete" ones debatable (DistributeChicken, SetBowlsForSoup, RemoveSteamedVegetables: "on the dining counter" may only say which plates are meant) and did not count PlaceDishesBySink as stricter,
since any check needs some number for "next to". Counted that way, 2 or 3 of 20 are faulty, depending on whether 70 % open is "fully". So three verdicts are firm (ClearSinkArea, HotDogSetup, OpenFridgeDrawer) and four are disputed; the last column says which.

Two things are true of nearly all checks and are not counted above: they never mind a dish that is upside down, nor a bystander
knocked to the floor; and most also want the robot's hand away, which no instruction mentions (264 of 352).

| task | instruction, shortened | verdict | why | shown in the simulator | the judge |
| --- | --- | --- | --- | --- | --- |
| ClearSinkArea | clear the mugs and bowl far away from the sink | wrong | measures the distance to the food in the sink, not to the sink: carrying only the food away passes, and so do a mug or the bowl on the floor | yes | agrees |
| OpenFridgeDrawer | fully open the fridge drawer | incomplete | 70 % open is enough | yes, at 87 % open | mostly agrees |
| DistributeChicken | one drumstick on each plate on the dining counter | incomplete | the plates may be anywhere, also on the floor | yes, for both plates | **disputed** |
| SetBowlsForSoup | bowls to the plates on the dining table | incomplete | the plates may be anywhere, also on the floor | yes, for one of two plates; the other plate came to rest on a stool | **disputed** |
| RemoveSteamedVegetables | vegetables onto the plate on the counter | incomplete | the plate may be anywhere | no | **disputed** |
| PlaceDishesBySink | cup and bowl on the counter next to the sink | stricter | "next to" is 15 cm, which nobody is told | yes | **disputed** |
| HotDogSetup | bun and sausage on the plate, condiment next to it | stricter | a sausage lying in the bun on the plate is refused, because it has to touch the plate itself; "next to" is 35 cm between the centres | yes | agrees |
| WashLettuce | wash the lettuce by running water over it | history | 25 time steps under water, also an unstated number | no | agrees |
| MultistepSteaming | five steps with tap, sink, pot and burner | history | the water must have been on while the vegetable was in the sink | no | agrees |
| MoveToFreezerDrawer | into the freezer drawer "to begin freezing them" | fits, doubtful | drawer and freezer may stay open, so nothing freezes | no | agrees |
| RefillCondimentStation | condiment from the cabinet to the dining table | fits | | no | agrees |
| StackBowlsInSink | stack the bowls in the sink | fits | | yes | agrees |
| RetrieveIceTray | ice cube tray to the dining counter | fits | | no | agrees |
| MaximizeFreezerSpace | two things to the other rack, shut the freezer | fits | | yes | agrees |
| ArrangeBreadBowl | bread into the bowl, bowl to the dining counter | fits | | yes | agrees |
| RetrieveMeat | meat from the fridge to the cutting board | fits | | no | agrees |
| AddLemonToFish | lemon wedge onto the plate with fish | fits | | no | agrees |
| AddIceCubes | the two or three ice cubes into the blender | fits | | no | agrees |
| FryingPanAdjustment | pan to another burner, turn it on | fits | the old burner may stay on, which the instruction does not mention | no | agrees |
| CandleCleanup | two decorations into the cabinet, shut it | fits | | yes | agrees |
