"""
Dataclasses whose fields are validated whenever an instance is made or read from JSON.

.. note:: Needs the extra ``validation``, which installs pydantic.
"""

from __future__ import annotations

import dataclasses
import importlib.util

from typing_extensions import Any, Self, dataclass_transform

from krrood.adapters.exceptions import PydanticNotInstalled
from krrood.adapters.json_field import JSONField
from krrood.adapters.json_serializer import SubclassJSONSerializer

if importlib.util.find_spec("pydantic") is None:
    raise PydanticNotInstalled()

from pydantic import TypeAdapter
from pydantic.dataclasses import dataclass as pydantic_dataclass

# %% validated dataclasses


@dataclass_transform(kw_only_default=True, field_specifiers=(dataclasses.field,))
class ValidatedDataclass(SubclassJSONSerializer):
    """
    A dataclass for data whose shape someone else controls, checked against its field
    types when an instance is made or read from JSON.

    Every subclass is a pydantic dataclass without a decorator. A nested object is
    written and read as the class its field is typed with, never as a subclass of it.
    """

    def __init_subclass__(cls, **kwargs: Any) -> None:
        """
        Make the subclass a pydantic dataclass.
        """
        super().__init_subclass__(**kwargs)
        pydantic_dataclass(cls, kw_only=True)

    def to_json(self, **kwargs: Any) -> dict[str, Any]:
        """
        :meth:`SubclassJSONSerializer.to_json`, followed by every field in its JSON
        form.
        """
        return {
            **super().to_json(**kwargs),
            **TypeAdapter(type(self)).dump_python(self, mode="json"),
        }

    @classmethod
    def _from_json(cls, *, data: dict[str, Any], **kwargs: Any) -> Self:
        """
        Read an instance, the class of every nested object given by its field.

        :raises pydantic.ValidationError: If a value is missing or has the wrong type.
        """
        return TypeAdapter(cls).validate_python(
            {key: value for key, value in data.items() if key != JSONField.TYPE}
        )
