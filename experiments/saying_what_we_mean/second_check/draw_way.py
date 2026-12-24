"""
Draws one of the saved ways a drawn task was left as a picture.

Runs in the simulator's Python environment: PYTHONPATH=. python second_check/draw_way.py
<file in houses/> <name of the way> <picture.png>
"""

from __future__ import annotations

import sys
from pathlib import Path

from draw_state import draw
from ways import House

if __name__ == "__main__":
    house, way, picture = sys.argv[1:]
    draw(states=House.load(Path(house)).to_task_states(), name=way).save(picture)
