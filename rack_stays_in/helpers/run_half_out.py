"""Run run_oven_chain.py with the rack starting half out (15.8 of 31.7 cm), as in RoboCasa's own job, instead of fully in: same arguments, from a checkout's root."""
import runpy
from experiments.robocasa_atomic_tasks.oven_chain import OvenJob
from experiments.robocasa_atomic_tasks.oven_kitchen import OvenState

OvenJob.state_before = lambda job: OvenState(door_share=1.0, rack_share=0.5)
runpy.run_path("experiments/scripts/robocasa_atomic_tasks/run_oven_chain.py", run_name="__main__")
