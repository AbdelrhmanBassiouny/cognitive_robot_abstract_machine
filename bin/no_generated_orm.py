"""pytest plugin: the generated ORM interface is not built in this container; an empty module stands in for it."""
import sys, types
sys.modules["experiments.orm.ormatic_interface"] = types.ModuleType("experiments.orm.ormatic_interface")
