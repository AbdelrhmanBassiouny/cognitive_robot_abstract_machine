from __future__ import annotations

import ast
import inspect
import textwrap

from typing_extensions import Any

from krrood.entity_query_language.verbalization.fragments.source_reference import (
    SourceReference,
)
from krrood.patterns.caching import weak_key_cache


def first_docstring_line(documented_object: Any) -> str | None:
    """:return: The first non-empty line of *documented_object*'s docstring, or ``None``."""
    if documented_object is None:
        return None
    docstring = inspect.getdoc(documented_object)
    if not docstring:
        return None
    for line in docstring.splitlines():
        stripped = line.strip()
        if stripped:
            return stripped
    return None


def _annotated_target_name(node: ast.AST) -> str | None:
    """:return: The target name when *node* is an annotated assignment with a simple name target."""
    if not isinstance(node, ast.AnnAssign) or not isinstance(node.target, ast.Name):
        return None
    return node.target.id


def _string_expression_text(node: ast.AST) -> str | None:
    """:return: The text when *node* is a bare string expression that is not blank (a PEP 257
    attribute docstring), else ``None``."""
    if (
        not isinstance(node, ast.Expr)
        or not isinstance(node.value, ast.Constant)
        or not isinstance(node.value.value, str)
    ):
        return None
    return inspect.cleandoc(node.value.value).strip() or None


@weak_key_cache
def _attribute_docstrings(cls: type) -> dict[str, str]:
    """
    :param cls: The class whose own body to scan.
    :return: A mapping of field name to its whole PEP 257 attribute docstring, or an empty
        mapping when the source is unavailable (e.g. C-extension classes).
    """
    try:
        source = textwrap.dedent(inspect.getsource(cls))
    except (OSError, TypeError):
        return {}
    try:
        class_definition = ast.parse(source).body[0]
    except (SyntaxError, IndexError):
        return {}
    body = getattr(class_definition, "body", [])
    docstrings: dict[str, str] = {}
    for current, following in zip(body, body[1:]):
        name = _annotated_target_name(current)
        if name is None:
            continue
        text = _string_expression_text(following)
        if text is None:
            continue
        docstrings[name] = text
    return docstrings


def docstring_for_source_ref(source_reference: SourceReference) -> str | None:
    """
    Attribute documentation follows the project convention of a bare string expression
    immediately below the field definition (a PEP 257 attribute docstring).

    :param source_reference: The source reference to document.
    :return: The first docstring line for the class or field *source_reference* points
        at, or ``None`` when no documentation is found.
    """
    if source_reference.attribute is None:
        return first_docstring_line(source_reference.owner_type)
    docstring = _attribute_docstring(source_reference=source_reference)
    return docstring.splitlines()[0].strip() if docstring is not None else None


def attribute_documentation(*, source_reference: SourceReference) -> str | None:
    """
    :param source_reference: A field of a class.
    :return: Everything its docstring says, on one line, or ``None`` when it has none.
    """
    docstring = _attribute_docstring(source_reference=source_reference)
    return " ".join(docstring.split()) if docstring is not None else None


def _attribute_docstring(*, source_reference: SourceReference) -> str | None:
    """
    :param source_reference: A field of a class.
    :return: Its docstring, from the class itself or the nearest base that has one.
    """
    for clazz in source_reference.owner_type.__mro__:
        docstring = _attribute_docstrings(clazz).get(source_reference.attribute)
        if docstring is not None:
            return docstring
    return None
