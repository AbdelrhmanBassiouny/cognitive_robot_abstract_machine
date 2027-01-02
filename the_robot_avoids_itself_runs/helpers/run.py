"""python run.py VARIANT REPORT --seed N --jobs "rack out" : run_oven_chain.py with one change, and every press recorded."""
import runpy, sys
import experiments.robocasa_atomic_tasks.oven_chain  # noqa: the version checks are relaxed first
from experiments.robocasa_atomic_tasks import oven_rack, oven_rack_push
import press
import five_seven  # measuring only
variant = sys.argv.pop(1)
if variant != "as_it_is":
    import variants
    variants.apply(variant)
press.install([c for m in (oven_rack, oven_rack_push) for n, c in vars(m).items() if n in ("PullTheOvenRackOutAction", "PushTheOvenRackInAction")])
import os
if os.environ.get("SIDE_VIEW"):
    import side_view  # noqa: films the hand from the side
try:
    runpy.run_path("experiments/scripts/robocasa_atomic_tasks/run_oven_chain.py", run_name="__main__")
finally:
    press.write(sys.argv[1].replace(".json", ".press.gz"))
