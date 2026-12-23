"""
Dataclasses for data whose shape someone else controls, such as a dataset.

.. note:: Needs pydantic, which the extra ``validation`` installs.
"""

from __future__ import annotations

import dataclasses
from datetime import date, datetime, time, timedelta
from enum import Enum
from types import NoneType, UnionType

import typing_extensions
from pydantic import GetCoreSchemaHandler, PydanticUndefinedAnnotation, TypeAdapter
from pydantic.dataclasses import dataclass as pydantic_dataclass
from pydantic_core import CoreSchema
from typing_extensions import Any, ForwardRef, Self, Union, dataclass_transform

from krrood.adapters.exceptions import InstanceNotRestorableError, UnsupportedFieldError
from krrood.adapters.json_serializer import SubclassJSONSerializer
from krrood.class_diagrams.leaf_kind import LeafKind

# %% validated dataclasses


@dataclass_transform(kw_only_default=True, field_specifiers=(dataclasses.field,))
class ValidatedDataclass(SubclassJSONSerializer):
    """
    A dataclass for data whose shape someone else controls, checked against its field
    types when an instance is made or read from JSON.

    Every subclass is a pydantic dataclass without a decorator. A field it does not
    support raises an :class:`UnsupportedFieldError` once its type can be resolved.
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
        Refuse unsupported fields before pydantic describes the class.
        """
        stored_fields = {field.name: field for field in dataclasses.fields(cls)}
        described_fields = cls.__pydantic_fields__
        for name in stored_fields | described_fields:
            field = cls.__dataclass_fields__[name]
            is_in_json = name in stored_fields and name in described_fields
            if not is_in_json or not field.compare:
                raise UnsupportedFieldError(owner=cls, field=field)
            cls._check_field_type(
                field=field, annotation=described_fields[name].annotation
            )
        return handler(source)

    @classmethod
    def _check_field_type(
        cls, *, field: dataclasses.Field[Any], annotation: Any
    ) -> None:
        """
        :param annotation: The type of the field, or a part of it.
        :raises UnsupportedFieldError: If the field may hold values its JSON would lose.
        :raises PydanticUndefinedAnnotation: If a name in the annotation is not defined
            yet, which makes pydantic build the class again at its first use.
        """
        if isinstance(annotation, ForwardRef):
            annotation = typing_extensions.evaluate_forward_ref(
                annotation, owner=cls, format=typing_extensions.Format.FORWARDREF
            )
        if isinstance(annotation, ForwardRef):
            name = annotation.__forward_arg__
            raise PydanticUndefinedAnnotation(name=name, message=name)
        origin = typing_extensions.get_origin(annotation)
        parts = typing_extensions.get_args(annotation)
        is_union = origin in (Union, UnionType)
        is_optional = is_union and len(parts) == 2 and NoneType in parts
        is_collection = origin in (list, set, frozenset, tuple, dict) and len(parts) > 0
        if is_optional or is_collection:
            for part in parts:
                if part is not Ellipsis:
                    cls._check_field_type(field=field, annotation=part)
            return
        is_supported = (
            annotation in (*LeafKind.JSON_SCALAR.value, date, datetime, time, timedelta)
            or isinstance(annotation, type)
            and issubclass(annotation, (Enum, ValidatedDataclass))
            and annotation is not ValidatedDataclass
        )
        if not is_supported:
            raise UnsupportedFieldError(owner=cls, field=field)

    def to_json(self, **kwargs: Any) -> dict[str, Any]:
        """
        :meth:`SubclassJSONSerializer.to_json`, followed by every field.

        :raises pydantic.ValidationError: If a field was assigned a value of a wrong
            type.
        :raises InstanceNotRestorableError: If the JSON would be read as a different
            instance, for example because a field holds an instance of a subclass.
        """
        values = TypeAdapter(type(self)).dump_python(self, mode="json", warnings=False)
        restored = self._from_json(data=values)
        if restored != self:
            raise InstanceNotRestorableError(instance=self, restored=restored)
        return {**super().to_json(**kwargs), **values}

    @classmethod
    def _from_json(cls, *, data: dict[str, Any], **kwargs: Any) -> Self:
        """
        Read an instance, ignoring keys no field is named after.

        :raises pydantic.ValidationError: If a value is missing or has the wrong type.
        """
        return TypeAdapter(cls).validate_python(data)
