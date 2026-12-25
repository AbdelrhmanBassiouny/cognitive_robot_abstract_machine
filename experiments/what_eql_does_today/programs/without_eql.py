"""
The same uses with what one would take instead of EQL: conditions of a library for
databases (SQLAlchemy), and Python's own syntax tree.
"""

from __future__ import annotations

import ast
from pathlib import Path

from krrood.ormatic.data_access_objects.helper import to_data_access_object
from sqlalchemy import and_, select
from sqlalchemy.orm import Session
from sqlalchemy.orm.evaluator import _EvaluatorCompiler
from sqlalchemy.sql import visitors
from sqlalchemy.sql.elements import BindParameter, ColumnElement
from typing_extensions import Any

from showing import Shown, names_of
from stored_workshop import StoredWorkshop
from workshop import Part, make_workshop

# %% conditions of a library for databases


def _table_of_parts() -> Any:
    """
    :return: The class SQLAlchemy keeps the parts in.
    """
    _, parts = make_workshop(parts=1)
    StoredWorkshop(parts=parts)
    return type(to_data_access_object(source_object=parts[0]))


def database_condition_on_objects() -> Shown:
    """
    One condition, written for a database and then worked out on objects in memory.
    """
    _, parts = make_workshop(parts=30)
    table = _table_of_parts()
    condition = and_(table.temperature > 70, table.weight > 3)
    decide = _EvaluatorCompiler(table).process(condition)
    return Shown(
        should_be=names_of(
            part for part in parts if part.temperature > 70 and part.weight > 3
        ),
        came_out=names_of(
            part for part in parts if decide(to_data_access_object(source_object=part))
        ),
    )


def database_condition_over_a_relation_on_objects() -> Shown:
    """
    A condition on the machine of a part, worked out on objects in memory.
    """
    _, parts = make_workshop(parts=30)
    table = _table_of_parts()
    machine = table.made_by.property.mapper.class_
    condition = table.made_by.has(machine.limit > 70)
    decide = _EvaluatorCompiler(table).process(condition)
    return Shown(
        should_be=names_of(part for part in parts if part.made_by.limit > 70),
        came_out=names_of(
            part for part in parts if decide(to_data_access_object(source_object=part))
        ),
    )


def change_a_database_condition() -> Shown:
    """
    A program changes a number inside a condition for a database.
    """
    _, parts = make_workshop(parts=30)
    stored = StoredWorkshop(parts=parts)
    table = type(to_data_access_object(source_object=parts[0]))

    def lowered(element: Any) -> ColumnElement | None:
        if isinstance(element, BindParameter) and element.value == 70:
            return element._with_value(50)
        return None

    changed = visitors.replacement_traverse(table.temperature > 70, {}, lowered)
    with Session(stored.engine) as session:
        found = session.scalars(select(table).where(changed)).all()
        came_out = names_of(found)
    return Shown(
        should_be=names_of(part for part in parts if part.temperature > 50),
        came_out=came_out,
        detail=str(changed),
    )


# %% Python's own syntax tree


class _LowerTheLimit(ast.NodeTransformer):
    """
    Replaces the number 70 by 50.
    """

    def visit_Constant(self, node: ast.Constant) -> ast.Constant:
        return ast.Constant(50) if node.value == 70 else node


def _read_condition() -> ast.Module:
    """
    :return: The syntax tree of a condition in plain Python.
    """
    return ast.parse(
        (Path(__file__).parent.parent / "snippets" / "hot_and_heavy.py").read_text()
    )


def _run(*, tree: ast.Module) -> list[str]:
    """
    :param tree: A module with the function ``is_wanted``.
    :return: The names of the parts it accepts.
    """
    names: dict[str, Any] = {}
    exec(compile(ast.fix_missing_locations(tree), "changed", "exec"), names)
    return names_of(filter(names["is_wanted"], make_workshop(parts=30)[1]))


def change_a_python_condition() -> Shown:
    """
    A program changes a number inside a condition in plain Python.
    """
    _, parts = make_workshop(parts=30)
    return Shown(
        should_be=names_of(
            part for part in parts if part.temperature > 50 and part.weight > 3
        ),
        came_out=_run(tree=_LowerTheLimit().visit(_read_condition())),
    )


def which_part_of_a_python_condition_is_false() -> Shown:
    """
    Ten lines that name the false parts of a condition in plain Python, all of them.
    """
    cold_and_light = Part(
        name="one",
        temperature=20.0,
        weight=1.0,
        checked=False,
        made_by=make_workshop(parts=1)[0][0],
    )
    condition = _read_condition().body[1].body[1].value
    false_parts = [
        ast.unparse(value)
        for value in condition.values
        if not eval(ast.unparse(value), {"part": cold_and_light})
    ]
    return Shown(
        should_be=["part.temperature > 70", "part.weight > 3"], came_out=false_parts
    )
