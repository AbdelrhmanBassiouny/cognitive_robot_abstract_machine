"""
Versions of the rule trees of all queries, so that an evaluation reads the rules as they
were when it was started, whatever is changed while it is under way.
"""

from __future__ import annotations

import threading
import uuid
import weakref
from collections.abc import Collection, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field

from typing_extensions import ClassVar, TYPE_CHECKING

if TYPE_CHECKING:
    from krrood.entity_query_language.core.base_expressions import (
        Filter,
        SymbolicExpression,
    )


@dataclass(kw_only=True, eq=False)
class ProgramVersion:
    """
    The state of every rule tree from one change of a rule tree to the next one.

    A version lives as long as an evaluation reads it. A change leaves the rule tree
    that it replaces with the filter that held it, for the versions that live then.
    """

    rules_lock: ClassVar[threading.RLock] = threading.RLock()
    """
    Held while a rule tree is changed, moved or copied.
    """

    _versions_being_read: ClassVar[weakref.WeakSet[ProgramVersion]] = weakref.WeakSet()
    """
    The versions that evaluations read.
    """

    _reference_to_current: ClassVar[weakref.ref[ProgramVersion] | None] = None
    """
    Refers to the version that no change has ended yet, if an evaluation reads it.
    """

    @classmethod
    def current(cls) -> ProgramVersion:
        """
        :return: The version that no change has ended yet.
        """
        with cls.rules_lock:
            reference = cls._reference_to_current
            version = None if reference is None else reference()
            if version is None:
                version = cls()
                cls._versions_being_read.add(version)
                cls._reference_to_current = weakref.ref(version)
            return version

    @classmethod
    @contextmanager
    def start_next_version(
        cls, *, changed_filters: Collection[Filter]
    ) -> Iterator[None]:
        """
        Start a new version with the rules that are changed inside the block.

        :param changed_filters: The filters whose rule trees are changed.
        """
        with cls.rules_lock:
            for filter_expression in changed_filters:
                filter_expression._keep_rule_tree_for_(
                    versions=cls._versions_being_read
                )
            cls._reference_to_current = None
            yield


@dataclass(kw_only=True, eq=False)
class ProgramReading:
    """
    The rule trees that one evaluation reads, all of the same version.
    """

    version: ProgramVersion | None = field(default_factory=ProgramVersion.current)
    """
    The version that is read, or ``None`` once the evaluation has ended.
    """

    _rule_trees: dict[uuid.UUID, SymbolicExpression] = field(
        init=False, default_factory=dict
    )
    """
    The rule trees read so far, by the identifiers of their filters.
    """

    def find_rule_tree(self, *, filter_expression: Filter) -> SymbolicExpression:
        """
        :param filter_expression: The filter that holds the rule tree.
        :return: The rule tree as the evaluation reads it, or its present state if the
            evaluation has ended without reading it.
        """
        filter_id = filter_expression._id_
        if filter_id not in self._rule_trees:
            version = self.version or ProgramVersion.current()
            self._rule_trees[filter_id] = filter_expression._rule_tree_in_(
                version=version
            )
        return self._rule_trees[filter_id]

    def find_conditions_root(
        self, *, expression: SymbolicExpression
    ) -> SymbolicExpression:
        """
        :param expression: An expression that is evaluated.
        :return: Its :attr:`SymbolicExpression._conditions_root_` as the evaluation
            reads it.
        """
        filter_expression = expression._filter_
        if filter_expression is None:
            return expression._conditions_root_
        return self.find_rule_tree(filter_expression=filter_expression)
