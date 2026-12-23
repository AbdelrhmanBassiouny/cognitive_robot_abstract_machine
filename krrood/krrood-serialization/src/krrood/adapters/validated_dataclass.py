"""
Dataclasses whose fields are validated whenever an instance is made or read from JSON.

.. note:: Needs pydantic, which the extra ``validation`` installs.
"""

from __future__ import annotations

import dataclasses

from pydantic import GetCoreSchemaHandler, TypeAdapter
from pydantic.dataclasses import dataclass as pydantic_dataclass
from pydantic_core import CoreSchema, core_schema
from typing_extensions import Any, Callable, Self, dataclass_transform

from krrood.adapters.exceptions import SubclassInstanceNotSerializableError
from krrood.adapters.json_field import JSONField
from krrood.adapters.json_serializer import SubclassJSONSerializer

# %% validated dataclasses


@dataclass_transform(kw_only_default=True, field_specifiers=(dataclasses.field,))
class ValidatedDataclass(SubclassJSONSerializer):
    """
    A dataclass for data whose shape someone else controls, checked against its field
    types when an instance is made or read from JSON.

    Every subclass is a pydantic dataclass without a decorator. A nested validated
    dataclass is written and read as the class its field is typed with.
    """

    def __init_subclass__(cls, **kwargs: Any) -> None:
        """
        Make the subclass a pydantic dataclass.
        """
        super().__init_subclass__(**kwargs)
        pydantic_dataclass(cls, kw_only=True)

    @classmethod
    def __get_pydantic_core_schema__(
        cls, source: type, handler: GetCoreSchemaHandler
    ) -> CoreSchema:
        """
        Unlike :meth:`SubclassJSONSerializer.__get_pydantic_core_schema__`, convert
        field by field, and refuse to write an instance of a subclass.
        """

        def write(value: Self, write_fields: Callable[[Self], Any]) -> Any:
            """
            Write the fields if none would be left out.
            """
            if type(value) is not cls:
                raise SubclassInstanceNotSerializableError(
                    declared_class=cls, instance_class=type(value)
                )
            return write_fields(value)

        schema = handler(source)
        schema["serialization"] = core_schema.wrap_serializer_function_ser_schema(write)
        return schema

    def to_json(self, **kwargs: Any) -> dict[str, Any]:
        """
        :meth:`SubclassJSONSerializer.to_json`, followed by every field in its JSON
        form.

        :raises pydantic_core.PydanticSerializationError: If a field holds a value its
            type does not name, such as an instance of a subclass.
        """
        return {
            **super().to_json(**kwargs),
            **TypeAdapter(type(self)).dump_python(
                self, mode="json", context=kwargs, warnings="error"
            ),
        }

    @classmethod
    def _from_json(cls, *, data: dict[str, Any], **kwargs: Any) -> Self:
        """
        Read an instance, the class of every nested validated dataclass given by its
        field.

        :raises pydantic.ValidationError: If a value is missing or has the wrong type.
        """
        return TypeAdapter(cls).validate_python(
            {key: value for key, value in data.items() if key != JSONField.TYPE},
            context=kwargs,
        )
