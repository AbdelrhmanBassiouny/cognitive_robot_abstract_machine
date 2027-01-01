import importlib, pkgutil, dataclasses, inspect
import experiments.robocasa_atomic_tasks as pkg
from cramph.node import StatechartNode
mods=["sink_actions","oven_rack","oven_rack_push","into_fixtures","sink_to_plate","counter_to_oven","skills","let_down_doors","oven_chain"]
for m in mods: importlib.import_module(f"experiments.robocasa_atomic_tasks.{m}")
def subs(c):
    for s in c.__subclasses__():
        yield s; yield from subs(s)
from krrood.entity_query_language.factories import *
from krrood.entity_query_language import factories
nodes=sorted({s for s in subs(StatechartNode) if s.__module__.startswith("experiments.robocasa_atomic")},key=lambda c:c.__qualname__)
rows=[(c,f) for c in nodes for f in dataclasses.fields(c) if f.type in ("float",float) and f.name in c.__dict__.get("__annotations__",{})]
from dataclasses import dataclass


@dataclass(kw_only=True)
class NumberInAPlan:
    action: type
    field_name: str
    default: object


numbers = [NumberInAPlan(action=c, field_name=f.name, default=f.default) for c, f in rows]
number = variable(NumberInAPlan, domain=numbers)
distances = list(an(entity(number).where(factories.contains(number.field_name, "distance"))).evaluate())
print(len(nodes), "action classes;", len(numbers), "numbers they declare;", len(distances), "called a distance")
for found in distances:
    print(found.action.__name__, found.field_name, found.default if isinstance(found.default, float) else "no default")
