"""
The attributes of a class that its property descriptors stand for.
"""

from __future__ import annotations

import inspect
from dataclasses import is_dataclass

import pytest

from krrood.class_diagrams.utils import classes_of_module
from krrood.ontomatic.property_descriptor.attribute_introspector import (
    DescriptorAwareIntrospector,
)
from krrood.ontomatic.property_descriptor.property_descriptor import PropertyDescriptor
from ..dataset.role_and_ontology import hobbies, university_ontology_like_classes

# %% descriptors declared by the class and by its bases

classes_with_descriptors = [
    clazz
    for module in (hobbies, university_ontology_like_classes)
    for clazz in classes_of_module(module)
    if is_dataclass(clazz)
]


@pytest.mark.parametrize("clazz", classes_with_descriptors)
def test_a_class_has_the_descriptors_that_reading_its_attributes_gives(clazz):
    attributes = [(name, inspect.getattr_static(clazz, name)) for name in dir(clazz)]
    expected = [
        (name, attribute)
        for name, attribute in attributes
        if isinstance(attribute, PropertyDescriptor) and not name.startswith("_")
    ]

    discovered = DescriptorAwareIntrospector().discover(owner_cls=clazz)

    assert [
        (attribute.public_name, attribute.property_descriptor)
        for attribute in discovered
        if attribute.property_descriptor is not None
    ] == expected
