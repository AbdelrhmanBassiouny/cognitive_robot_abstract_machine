This is the program by which the person decides, written for the robot's simulator. It is exactly what the person wants. Where it asks for less, for more or for something else than the order, the program is right and the order is not: write a goal that decides as the program does, and add nothing of your own. The names in it are the simulator's: {names}. `gripper_obj_far` is always true here. `check_obj_in_receptacle` means: the two touch, and the horizontal distance of their centres is less than 0.7 times the receptacle's radius. `obj_inside_of` means: inside. `check_obj_fixture_contact`, `check_contact` and `check_rack_contact` mean: touching; for a rack, touching the furniture and inside that shelf, counted from the bottom (0, 1, ...) or from the top (-1, -2, ...). `is_closed` means: every one of its doors is open by less than 0.005.

```python
{check}
```
{besides}
