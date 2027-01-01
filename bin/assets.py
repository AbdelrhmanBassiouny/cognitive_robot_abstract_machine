"""Download RoboCasa's kitchen assets with its MuJoCo version check relaxed, as the experiments do."""
import runpy, sys
from semantic_digital_twin.adapters.robocasa_dataset.mujoco_compat import robocasa_version_assertions_relaxed
with robocasa_version_assertions_relaxed():
    import robocasa
    sys.argv = ["download", "--type", "all"]
    runpy.run_module("robocasa.scripts.download_kitchen_assets", run_name="__main__")
