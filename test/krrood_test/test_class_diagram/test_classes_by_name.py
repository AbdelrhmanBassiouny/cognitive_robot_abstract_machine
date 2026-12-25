"""
The names under which a class diagram offers its classes to unresolved annotations.
"""

from __future__ import annotations

from krrood.class_diagrams.class_diagram import ClassDiagram
from ..dataset import example_classes
from ..dataset.example_classes import (
    GenericClass,
    GenericClassAssociation,
    KRROODPose,
    KRROODPosition,
)
from ..dataset.role_and_ontology import university_ontology_like_classes
from . import annotation_resolution_shadowing_module as shadowing_module

# %% which class a name stands for


def test_the_class_added_last_stands_for_a_shared_name():
    dataset_person = university_ontology_like_classes.Person
    shadowing_person = shadowing_module.Person

    diagram = ClassDiagram(classes=[dataset_person, shadowing_person])
    reversed_diagram = ClassDiagram(classes=[shadowing_person, dataset_person])

    name = dataset_person.__name__
    assert diagram.classes_by_name[name] is shadowing_person
    assert reversed_diagram.classes_by_name[name] is dataset_person


def test_a_specialized_generic_does_not_stand_for_the_name_of_its_origin():
    diagram = ClassDiagram(classes=[GenericClass, GenericClassAssociation])

    specialized_classes = [
        wrapped_class.clazz
        for wrapped_class in diagram.wrapped_classes
        if not isinstance(wrapped_class.clazz, type)
    ]
    assert GenericClass[float] in specialized_classes
    assert diagram.classes_by_name[GenericClass.__name__] is GenericClass
    assert not set(specialized_classes) & set(diagram.classes_by_name.values())


def test_a_cleared_diagram_offers_no_names():
    diagram = ClassDiagram(classes=[KRROODPosition])
    assert diagram.classes_by_name == {KRROODPosition.__name__: KRROODPosition}

    diagram.clear()

    assert diagram.classes_by_name == {}


def test_a_class_added_to_a_subdiagram_is_not_offered_by_the_original():
    diagram = ClassDiagram(classes=[KRROODPosition])
    subdiagram = diagram.to_subdiagram_without_inherited_associations()

    subdiagram.add_node(clazz=GenericClass)

    assert subdiagram.classes_by_name == {
        KRROODPosition.__name__: KRROODPosition,
        GenericClass.__name__: GenericClass,
    }
    assert diagram.classes_by_name == {KRROODPosition.__name__: KRROODPosition}


# %% resolving annotations


def test_resolving_the_annotations_of_a_class_reads_no_other_class(monkeypatch):
    """
    Building a diagram resolves the annotations of each of its classes, so reading every
    class here would read them all once per class.
    """
    diagram = ClassDiagram(classes=[KRROODPose, KRROODPosition])
    wrapped_pose = diagram.get_wrapped_class(clazz=KRROODPose)
    type_hints = wrapped_pose.type_hints
    del wrapped_pose.type_hints
    diagrams_read = []
    monkeypatch.setattr(ClassDiagram, "wrapped_classes", property(diagrams_read.append))

    assert wrapped_pose.type_hints == type_hints
    assert type_hints["position"] is example_classes.KRROODPosition
    assert diagrams_read == []
