"""Persist an EQL-native RDR as a Python module — no JSON, no strings-as-rules.

The rule tree is a live EQL expression DAG. To save it we *unparse* the
DAG back into the same ``with refinement(...) / alternative(...):
add(...)`` syntax used to author rule trees by hand, using the stdlib
:mod:`ast` module to guarantee syntactically valid output; loading is
just importing that module and reading the rebuilt DAG.
"""

from __future__ import annotations

import ast
import inspect
import os
import tempfile
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from textwrap import indent

from typing_extensions import TYPE_CHECKING, Any, Callable

from krrood.code_generation.ast_helpers import (
    ast_attribute_access,
    ast_call,
    ast_load_name,
    ast_unparse_expression,
    ast_unparse_statements,
    ast_with_block,
)
from krrood.code_generation.function_case import FunctionCaseGenerator
from krrood.code_generation.formatting import remove_unused_imports
from krrood.code_generation.generator import CodeGenerator
from krrood.code_generation.imports import get_imports_from_types
from krrood.code_generation.naming import camel_case_to_lower_camel_case
from krrood.code_generation.object_to_source import render_dict_literal
from krrood.code_generation.source_emission import ValueSourceEmitter
from krrood.entity_query_language.core.base_expressions import SymbolicExpression
from krrood.entity_query_language import factories
from krrood.entity_query_language.factories import add
from krrood.entity_query_language.rdr.exceptions import (
    EmptyRuleTreeError,
    MissingAddConclusionError,
)
from krrood.entity_query_language.rdr.function_case import FunctionCase
from krrood.entity_query_language.rules.conclusion import Add
from krrood.entity_query_language.rules.decomposition import DecomposedRuleTree
from krrood.entity_query_language.source_emission import (
    BranchSourceEmitter,
    ConditionEmissionContext,
    ConditionSourceEmitter,
)
from krrood.patterns.classproperty import classproperty

if TYPE_CHECKING:
    from krrood.entity_query_language.rdr.rule_acceptance import RecordedCases
    from krrood.entity_query_language.rdr.single_class import EQLSingleClassRDR


# %% names a saved module defines


class RippleDownRulesModuleAttribute(StrEnum):
    """The attributes a saved RDR module defines so that loading it can rebuild
    the RDR."""

    CASE_TYPE = "RDR_CASE_TYPE"
    """The RDR's case type."""

    CONCLUSION_ATTRIBUTE = "RDR_CONCLUSION_ATTRIBUTE"
    """The name of the case-type attribute the RDR concludes."""

    CASE_VARIABLE = "RDR_CASE_VARIABLE"
    """The ``Variable`` the rules are written over."""

    QUERY = "RDR_QUERY"
    """The built query holding the rule tree."""

    CORNER_CASES = "RDR_CORNER_CASES"
    """The corner cases, keyed by the position of their rule in pre-order."""

    RECORDED_CASES = "RDR_RECORDED_CASES"
    """Every recorded case with its conclusion, left out when none are kept."""


# %% rule tree -> AST


@dataclass(kw_only=True)
class RuleTreeSourceEmitter:
    """Builds the :mod:`ast` statements that rebuild a rule tree in the syntax
    rule trees are authored in by hand."""

    context: ConditionEmissionContext
    """The state shared by every emitter of the generated source."""

    conclusion_target: ast.expr
    """The expression every rule's ``add(...)`` adds its conclusion to."""

    def emit_rule_body(self, *, rule_tree: DecomposedRuleTree) -> list[ast.stmt]:
        """Emit the ``add(...)`` statement of a rule, followed by a ``with``
        block for each of its branches.

        :param rule_tree: The rule and its branches.
        :return: The statements that rebuild the rule.
        """
        conclusion = self.conclusion_node(condition=rule_tree.base_condition)
        statements: list[ast.stmt] = [
            ast.Expr(
                value=ast_call(
                    add.__name__,
                    [
                        self.conclusion_target,
                        ConditionSourceEmitter.emit_source(
                            subject=conclusion, context=self.context
                        ),
                    ],
                )
            )
        ]
        for branch in rule_tree.branches:
            branch_opening = BranchSourceEmitter.emit_source(
                subject=branch, context=self.context
            )
            nested_body = self.emit_rule_body(rule_tree=branch.subtree)
            statements.append(ast_with_block(branch_opening, nested_body))
        return statements

    def conclusion_node(self, *, condition: SymbolicExpression) -> SymbolicExpression:
        """The node holding the value a rule concludes.

        :param condition: The rule's condition, which holds its ``Add``
            conclusion.
        :return: The node the ``Add`` conclusion adds.
        """
        for conclusion in condition._conclusions_:
            if isinstance(conclusion, Add):
                return conclusion.right
        raise MissingAddConclusionError(condition=condition)


# %% names a saved module binds besides its handles


class RippleDownRulesModuleLocalName(StrEnum):
    """The names a saved RDR module binds for itself, which no case variable may
    take."""

    QUERY = "query"
    """The query the rules are added to."""


# %% RDR <-> module


@dataclass(kw_only=True)
class RippleDownRulesSerializer:
    """Writes an :class:`EQLSingleClassRDR` as a Python module that rebuilds it
    on import."""

    rdr: EQLSingleClassRDR
    """The RDR to write; it needs at least one rule."""

    recorded_cases: RecordedCases | None = None
    """The recorded cases to write along with the rules, ``None`` to leave them
    out."""

    @classproperty
    def rule_authoring_functions(cls) -> list[Callable[..., Any]]:
        """Every public function of :mod:`~krrood.entity_query_language.factories`,
        which a saved module may call."""
        return [
            member
            for member_name, member in vars(factories).items()
            if inspect.isfunction(member)
            and member.__module__ == factories.__name__
            and not member_name.startswith("_")
        ]

    @classproperty
    def rule_authoring_import(cls) -> str:
        """The import statement for every rule authoring function, of which a
        saved module keeps those it calls."""
        return "\n".join(get_imports_from_types(cls.rule_authoring_functions))

    @property
    def case_variable_name(self) -> str:
        """The name the saved module gives the case variable: the case type's name
        in lower camel case, with an underscore appended while a function the module
        calls or a name it binds already has it."""
        taken = {function.__name__ for function in self.rule_authoring_functions} | {
            local_name.value for local_name in RippleDownRulesModuleLocalName
        }
        name = camel_case_to_lower_camel_case(self.rdr.case_type.__name__)
        while name in taken:
            name += "_"
        return name

    @classproperty
    def templates_directory(cls) -> Path:
        """The directory holding this package's code-generation templates."""
        return Path(__file__).parent / "templates"

    @classproperty
    def module_template_name(cls) -> str:
        """The file name of the template a saved RDR module is rendered
        from."""
        return "rdr_module.py.jinja"

    @classproperty
    def case_class_and_rules_separator(cls) -> str:
        """
        The blank lines between a generated case class and the rule tree after it.
        """
        return "\n\n\n"

    def to_source(self, *, case_type_is_local: bool = False) -> str:
        """Python module source that rebuilds the same rule tree on import.

        :param case_type_is_local: Whether the case type is defined in
            the same file, so the module must not import it.
        :return: The module source.
        """
        if self.rdr.query is None:
            raise EmptyRuleTreeError()

        case_type = self.rdr.case_type
        variable_name = self.case_variable_name
        context = ConditionEmissionContext(
            variable_names_by_id={self.rdr.case_variable._id_: variable_name},
            referenced_types={case_type},
        )
        emitter = RuleTreeSourceEmitter(
            context=context,
            conclusion_target=ast_attribute_access(
                ast_load_name(variable_name), self.rdr.conclusion_attribute_name
            ),
        )
        rule_tree = DecomposedRuleTree.from_condition(
            condition=self.rdr.query._conditions_root_
        )
        base_condition = (
            ast_unparse_expression(
                ConditionSourceEmitter.emit_source(
                    subject=rule_tree.base_condition, context=context
                )
            )
            if self.rdr.query.is_constrained_or_grouped
            else None
        )
        body = indent(
            ast_unparse_statements(emitter.emit_rule_body(rule_tree=rule_tree)),
            "    ",
        )
        corner_cases = self._render_corner_cases(
            rule_tree=rule_tree, referenced_types=context.referenced_types
        )
        recorded_cases = self._render_recorded_cases(context=context)
        type_imports = self._render_type_imports(
            referenced_types=context.referenced_types,
            case_type_is_local=case_type_is_local,
        )

        generator = CodeGenerator(template_directory=str(self.templates_directory))
        return remove_unused_imports(
            generator.render(
                template_name=self.module_template_name,
                factory_import=self.rule_authoring_import,
                type_imports=type_imports,
                variable_name=variable_name,
                case_type_name=case_type.__name__,
                base_condition=base_condition,
                body=body,
                conclusion_attribute_name=self.rdr.conclusion_attribute_name,
                corner_cases_dict_src=corner_cases,
                recorded_cases_list_source=recorded_cases,
                module_attributes=RippleDownRulesModuleAttribute,
                local_names=RippleDownRulesModuleLocalName,
            )
        )

    def _render_corner_cases(
        self, *, rule_tree: DecomposedRuleTree, referenced_types: set[type]
    ) -> str:
        """Render the ``{index: constructor, ...}`` dict literal of the corner
        cases.

        :param rule_tree: The decomposed rule tree, whose rule order
            sets the indices.
        :param referenced_types: Extended in place with the types the
            corner cases need.
        :return: The dict literal source, ``"{}"`` when there are no
            corner cases.
        """
        corner_case_sources = self.rdr.corner_cases.to_ordered_sources(
            ordered_nodes=rule_tree.rule_conditions()
        )
        for case_source in corner_case_sources.values():
            referenced_types.update(case_source.referenced_types)
        return render_dict_literal(
            (repr(index), case_source.source)
            for index, case_source in sorted(corner_case_sources.items())
        )

    def _render_recorded_cases(
        self, *, context: ConditionEmissionContext
    ) -> str | None:
        """Render the ``[(constructor, conclusion), ...]`` list literal of the
        recorded cases.

        :param context: Extended in place with the types the cases and
            conclusions need.
        :return: The list literal source, ``None`` when no cases are kept.
        """
        if self.recorded_cases is None:
            return None
        lines = []
        for entry in self.recorded_cases.entries:
            case_source = self.rdr.corner_cases.serializer.to_source(
                instance=entry.case
            )
            context.referenced_types.update(case_source.referenced_types)
            conclusion = ast_unparse_expression(
                ValueSourceEmitter.emit_source(
                    subject=entry.conclusion, context=context
                )
            )
            lines.append(f"    ({case_source.source}, {conclusion}),\n")
        return f"[\n{''.join(lines)}]"

    def _render_type_imports(
        self, *, referenced_types: set[type], case_type_is_local: bool
    ) -> str:
        """Render the import statements for every type the generated module
        references.

        :param referenced_types: The types the rule tree and the corner
            cases reference.
        :param case_type_is_local: Whether to leave out the case type's
            own import.
        :return: The newline-joined import statements.
        """
        types_to_import = [
            referenced_type
            for referenced_type in referenced_types
            if not (case_type_is_local and referenced_type is self.rdr.case_type)
        ]
        return "\n".join(get_imports_from_types(types_to_import))

    def save(self, *, path: str) -> str:
        """Write the RDR's module to ``path``.

        :param path: The destination ``.py`` file.
        :return: The source written.
        """
        source = self.to_source()
        Path(path).write_text(source)
        return source

    def save_with_case(self, *, path: str) -> str:
        """
        Write the RDR's module to ``path``, preceded by the definition of its case type
        when that is a :class:`FunctionCase`; otherwise the same as :meth:`save`.

        :param path: The destination ``.py`` file.
        :return: The source written.
        """
        case_type = self.rdr.case_type
        if not (isinstance(case_type, type) and issubclass(case_type, FunctionCase)):
            return self.save(path=path)
        class_source = FunctionCaseGenerator().generate(
            function=case_type.function, class_name=case_type.__name__
        )
        source = (
            class_source
            + self.case_class_and_rules_separator
            + self.to_source(case_type_is_local=True)
        )
        Path(path).write_text(source)
        return source


# %% model savers


class ModelSaver(ABC):
    """
    Strategy for persisting a fitted RDR.

    Held by the RDR itself rather than by the expert's interface: what a model does with
    its own state is the RDR's concern, not the expert's.
    """

    @abstractmethod
    def save(self, rdr: EQLSingleClassRDR) -> None:
        """
        Persist ``rdr``'s current state.

        :param rdr: The RDR to persist.
        """

    def save_with_recorded_cases(
        self, *, rdr: EQLSingleClassRDR, recorded_cases: RecordedCases
    ) -> None:
        """
        Persist ``rdr``'s current state along with its recorded cases, which a saver
        that has no place for them leaves out.

        :param rdr: The RDR to persist.
        :param recorded_cases: Its recorded cases.
        """
        self.save(rdr)


class ModuleModelSaver(ModelSaver, ABC):
    """
    Persists a fitted RDR as a Python module via :meth:`RippleDownRulesSerializer.save_with_case`.
    """

    @abstractmethod
    def choose_path(self, *, rdr: EQLSingleClassRDR) -> str:
        """
        :param rdr: The RDR to persist.
        :return: The file to write, which is overwritten.
        """

    def save(self, rdr: EQLSingleClassRDR) -> None:
        RippleDownRulesSerializer(rdr=rdr).save_with_case(
            path=self.choose_path(rdr=rdr)
        )

    def save_with_recorded_cases(
        self, *, rdr: EQLSingleClassRDR, recorded_cases: RecordedCases
    ) -> None:
        RippleDownRulesSerializer(
            rdr=rdr, recorded_cases=recorded_cases
        ).save_with_case(path=self.choose_path(rdr=rdr))


@dataclass
class NullModelSaver(ModelSaver):
    """
    The saver used when a model should not be persisted.

    Persists nothing, so the fitting loop never branches on whether saving is
    configured.
    """

    def save(self, rdr: EQLSingleClassRDR) -> None:
        pass


@dataclass
class FileModelSaver(ModuleModelSaver):
    """
    Persists a fitted RDR to a named file.
    """

    path: str
    """Destination ``.py`` file path, overwritten on every save."""

    def choose_path(self, *, rdr: EQLSingleClassRDR) -> str:
        return self.path


@dataclass
class TemporaryModelSaver(ModuleModelSaver):
    """
    Persists a fitted RDR to a file in the platform's temporary directory.

    The destination is chosen on the first save and reused afterwards, so a caller who
    never named a path can still recover the rules an interrupted fit had authored by the
    time it stopped. :attr:`path` is where to look.
    """

    prefix: str = "eql_rdr_"
    """Leading text of the generated filename, so a stray file says what wrote it."""

    path: str | None = field(default=None, init=False)
    """Where the model was written, or ``None`` until the first save."""

    def choose_path(self, *, rdr: EQLSingleClassRDR) -> str:
        if self.path is None:
            handle, self.path = tempfile.mkstemp(
                prefix=f"{self.prefix}{rdr.case_type.__name__}_", suffix=".py"
            )
            os.close(handle)
        return self.path
