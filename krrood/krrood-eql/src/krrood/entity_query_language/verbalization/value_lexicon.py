"""
The words Python values and types read as in a verbalized query.
"""

from __future__ import annotations

import datetime
import enum

from typing_extensions import Any

from krrood.entity_query_language.utils import is_iterable

#: Human-readable nouns for the primitive types, whose bare ``__name__`` reads as programmer jargon
#: (*"int"*, *"str"*). Every other type keeps its ``__name__``.
_PRIMITIVE_TYPE_NOUNS = {
    int: "Integer",
    str: "Text",
    float: "floating-point number",
    bool: "Boolean",
}


def type_noun(type_: type) -> str:
    """
    Render a type as the noun it reads as in prose — the single type-name-as-noun point.

    :param type_: The class to name.
    :return: A friendly noun for a primitive (``int`` → *"Integer"*, ``float`` →
        *"floating-point number"*), else the class ``__name__``.

    >>> type_noun(int)
    'Integer'
    >>> type_noun(float)
    'floating-point number'
    """
    return _PRIMITIVE_TYPE_NOUNS.get(type_, type_.__name__)


def type_members(value: Any) -> list[type] | None:
    """
    :return: the classes of a non-empty iterable of types, or ``None`` when *value* is not
        such a collection.

    >>> type_members((int, str))
    [<class 'int'>, <class 'str'>]
    >>> sorted(type_members({int, str}), key=lambda t: t.__name__)
    [<class 'int'>, <class 'str'>]
    >>> type_members([1, 2]) is None
    True
    """
    if not is_iterable(value):
        return None
    members = list(value)
    if members and all(isinstance(member, type) for member in members):
        return members
    return None


def value_phrase(value: Any) -> str:
    """
    Render a Python value as the text a reader knows it by: a type as its noun, an enum
    member as its name, a date as a written date, ``None`` as *"nothing"* and anything
    else as its ``repr``.

    .. note:: A flag without any bit set has no name, so it reads as its ``repr``.

    :param value: Python value from a literal node.
    :return: Human-readable string representation.

    >>> value_phrase(None)
    'nothing'
    >>> value_phrase(int)
    'Integer'
    >>> value_phrase(datetime.datetime(2026, 5, 23))
    'May 23, 2026'
    >>> value_phrase(42)
    '42'
    """
    if value is None:
        return "nothing"
    if isinstance(value, type):
        return type_noun(value)
    if isinstance(value, enum.Enum):
        return value.name or repr(value)
    if isinstance(value, datetime.datetime):
        if value.time() == datetime.time.min:
            return value.strftime("%B %-d, %Y")
        return value.strftime("%B %-d, %Y at %H:%M")
    return repr(value)
