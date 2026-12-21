"""
Knowledge actions: what every action on a knowledge base has, whatever kind of knowledge
it changes and however its precondition is stated.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import Field, dataclass, fields

from typing_extensions import Any, Generic, TypeVar

from krrood.patterns.classproperty import classproperty
from krrood.patterns.subclass_safe_generic import SubClassSafeGeneric

# %% types an action binds

PreconditionType = TypeVar("PreconditionType")
"""
What a kind of knowledge action states its precondition as.
"""

EffectType = TypeVar("EffectType")
"""
What a kind of knowledge action states each of its effects as.
"""

# %% knowledge actions


@dataclass(kw_only=True)
class KnowledgeAction(Generic[PreconditionType, EffectType], SubClassSafeGeneric, ABC):
    """
    An action that changes knowledge, whose init dataclass fields are its parameters; an
    instance whose fields hold objects is a *ground action*.
    """

    @abstractmethod
    def precondition(self) -> PreconditionType:
        """
        :return: The condition on the parameters that holds where this action is
            applicable.
        """

    @abstractmethod
    def effects(self) -> list[EffectType]:
        """
        :return: What applying this action changes, each effect read in what the action
            is applied to as it is before the action.
        """

    @classproperty
    def parameters(cls) -> tuple[Field, ...]:
        """
        :return: The dataclass fields a ground action is built from: those passed to
            its constructor.
        """
        return tuple(parameter for parameter in fields(cls) if parameter.init)

    @property
    def parameter_values(self) -> dict[str, Any]:
        """
        :return: The object each parameter of this ground action holds, by parameter
            name.
        """
        return {
            parameter.name: getattr(self, parameter.name)
            for parameter in self.parameters
        }
