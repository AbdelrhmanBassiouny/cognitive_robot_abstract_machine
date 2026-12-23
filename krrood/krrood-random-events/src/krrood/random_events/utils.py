"""
The wrapper of the C++ objects behind events, intervals and sets.
"""

from __future__ import annotations

from abc import abstractmethod, ABC
from dataclasses import dataclass, field

from typing_extensions import Dict, Any, Self


@dataclass(kw_only=True)
class CPPWrapper(ABC):
    """
    Class for wrapping C++ objects.
    """

    cpp_object: Any = field(init=False)
    """
    The C++ object that this class wraps.
    """

    @abstractmethod
    def _from_cpp(self, *, cpp_object: Any) -> Self:
        """
        Create a new instance of this class from a C++ object.

        This method should also add fields that are python only to the instance that is
        created. This cannot be a class method since the values of the python-only
        fields are instance-specific.
        """
        raise NotImplementedError

    def _result_combined_with(self, *, other: Self, cpp_object: Any) -> Self:
        """
        :param other: The object this object was combined with.
        :param cpp_object: The C++ result of combining both objects.
        :return: The object that wraps the result.
        """
        return self._from_cpp(cpp_object=cpp_object)
