# How others pull drawers, doors and racks

I opened all four papers in full. None of them pulls an oven rack between an open door, the oven's front and a wall behind the robot; the counts are theirs, on other objects, and cannot be compared with ours one to one.

| Method | What it must be told or trained with | How it pulls | Reported result |
| --- | --- | --- | --- |
| [Jain and Kemp, 2010](https://repository.gatech.edu/entities/publication/4488b594-06fd-485d-ba82-3f4bfd305452) | Where the handle is and how it is turned | A hook on a soft arm pulls. The robot learns the path of the handle while it pulls. The base moves along, so the arm stays where it can work well | 37 of 40 pulls on 10 real doors and drawers |
| [Rühr and others, 2012](https://cvai.cit.tum.de/_media/spezial/bib/ruehr12icra.pdf) | Nothing about the cabinet; it looks for the handle itself | A gripper on a soft arm pulls and learns the path. The path is stored, and the next opening is planned around obstacles | 51.9% of 104 tries on 29 cabinets in 5 real kitchens |
| [Mittal and others, 2021](https://arxiv.org/abs/2103.10534) | A model of the object, from which the path of the handle is planned | Arm and base are planned together some time ahead, with distances to all obstacles | In simulation 93% with the whole body, 13% with the arm alone |
| [Xiong and others, 2024](https://arxiv.org/abs/2401.14403) | Demonstrations on 12 objects, then under one hour of practice on each new object | Learned choice of grasp and of motion | 50% before practice, 95% after, on 20 real objects |
| **Ours** | The simulation tells it the rack, its bar and the direction it slides | Only the path of the bar is fixed; the whole body follows it and gives way to obstacles, looking one step ahead | see `pulling_the_rack_along_its_path.md`; one simulated oven only |

**What this says about our pull.**

- The first and the third also prescribe only the path of the handle and let the whole body follow. So our repair is known good practice, **not a new idea**.
- In the third paper the arm alone reaches 13% and arm and base together 93%. That points the same way as our finding.
- Ours is told more than the first two: they learn the path while pulling, ours gets it from the simulation.
- Ours looks less far ahead than the third: it sees one step and can walk into a dead end.
- Ours does not sense force. The first two pull with a soft arm, which a real oven would ask for too.

**Not opened:** the Semantic Scholar search refused me (too many requests), so I may have missed newer work on oven racks in particular.
