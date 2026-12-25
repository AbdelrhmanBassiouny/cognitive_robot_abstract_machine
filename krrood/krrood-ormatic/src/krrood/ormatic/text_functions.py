"""
SQL functions over texts whose name differs between databases.
"""

from __future__ import annotations

from sqlalchemy import JSON, ColumnElement, Enum, Integer, String
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.sql.compiler import SQLCompiler
from sqlalchemy.sql.functions import GenericFunction
from typing_extensions import Any

from krrood.ormatic.custom_types import TextValueType

# %% search within a text


class SubstringPosition(GenericFunction[int]):
    """
    The position of the first occurrence of the second text in the first, counted from
    one, or zero if the first text does not contain the second.

    No character of the second text stands for other characters, as it would in
    ``LIKE``.
    """

    type = Integer()
    """
    The SQL type of the position.
    """

    name = "instr"
    """
    The name of the function, except in PostgreSQL.
    """

    identifier = "substring_position"
    """
    The name SQLAlchemy registers this function under.
    """

    inherit_cache = True
    """
    Whether SQLAlchemy caches the compiled SQL.
    """

    def operands_without_text(self) -> list[ColumnElement]:
        """
        :return: The operands the database stores in a form that differs from their text,
            such as the full name of an enum member instead of its value.
        """
        return [
            operand
            for operand in self.clauses
            if isinstance(operand.type, Enum)
            or not isinstance(operand.type, (String, TextValueType, JSON))
        ]


@compiles(SubstringPosition, "postgresql")
def compile_substring_position_for_postgresql(
    substring_position: SubstringPosition, compiler: SQLCompiler, **options: Any
) -> str:
    """
    :param substring_position: The function call to compile.
    :param compiler: The compiler of the statement the call is part of.
    :param options: The options SQLAlchemy passes from one compiled element to the next.
    :return: The function call under the name PostgreSQL has for it.
    """
    return f"strpos{compiler.process(substring_position.clause_expr, **options)}"
