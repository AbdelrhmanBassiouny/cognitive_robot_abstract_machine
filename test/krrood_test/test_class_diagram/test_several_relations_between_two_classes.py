import pytest

from krrood.class_diagrams.class_diagram import (
    Association,
    ClassDiagram,
    Inheritance,
)

from ..dataset.example_classes import (
    DoubleKRROODPositionAggregator,
    KRROODPosition,
    KRROODPositions,
    KRROODPositionsSubclassWithAnotherKRROODPosition,
)

# %% a diagram where two fields of one class point at the same class


@pytest.fixture
def diagram() -> ClassDiagram:
    return ClassDiagram(
        classes=[
            KRROODPosition,
            KRROODPositions,
            KRROODPositionsSubclassWithAnotherKRROODPosition,
            DoubleKRROODPositionAggregator,
        ]
    )


# %% reading the relations


def test_every_association_between_two_classes_is_keyed(diagram):
    aggregator = diagram.get_wrapped_class(clazz=DoubleKRROODPositionAggregator)

    assert diagram.get_association_keys_by_source(include_field_name=True)[
        aggregator.index
    ] == {
        association.get_key(include_field_name=True)
        for association in diagram.associations
        if association.source == aggregator
    }


def test_the_diagram_without_inherited_associations_leaves_the_diagram_unchanged(
    diagram,
):
    relations = list(diagram._dependency_graph.edges())

    diagram.to_subdiagram_without_inherited_associations()

    assert list(diagram._dependency_graph.edges()) == relations


def test_only_inherited_associations_are_left_out(diagram):
    subclass = diagram.get_wrapped_class(
        clazz=KRROODPositionsSubclassWithAnotherKRROODPosition
    )
    inherited = {
        association.wrapped_field.name
        for association in diagram.associations
        if association.source == diagram.get_wrapped_class(clazz=KRROODPositions)
    }

    subdiagram = diagram.to_subdiagram_without_inherited_associations(
        include_field_name=True
    )

    assert {
        association.wrapped_field.name
        for association in subdiagram.associations
        if association.source == subclass
    } == {
        association.wrapped_field.name
        for association in diagram.associations
        if association.source == subclass
    } - inherited


def outgoing_associations(*, diagram: ClassDiagram, clazz: type) -> set[str]:
    """
    :return: The names of the fields of a class that the diagram has a relation for.
    """
    return {
        relation.wrapped_field.name
        for relation in diagram.get_out_edges(
            cls=diagram.get_wrapped_class(clazz=clazz)
        )
        if isinstance(relation, Association)
    }


def test_reading_the_subdiagram_leaves_the_relations_of_the_diagram(
    diagram: ClassDiagram,
) -> None:
    """
    Reading the relations of the smaller diagram first does not take the inherited ones
    from the diagram it was made of.
    """
    subclass = KRROODPositionsSubclassWithAnotherKRROODPosition
    subdiagram = diagram.to_subdiagram_without_inherited_associations(
        include_field_name=True
    )

    kept = outgoing_associations(diagram=subdiagram, clazz=subclass)

    inherited = outgoing_associations(diagram=diagram, clazz=KRROODPositions)
    assert inherited
    assert outgoing_associations(diagram=diagram, clazz=subclass) == kept | inherited


def test_a_diagram_read_before_does_not_change_its_subdiagram(
    diagram: ClassDiagram,
) -> None:
    """
    The smaller diagram leaves inherited relations out, whatever was read of the diagram
    it is made of.
    """
    subclass = KRROODPositionsSubclassWithAnotherKRROODPosition
    every = outgoing_associations(diagram=diagram, clazz=subclass)
    inherited = outgoing_associations(diagram=diagram, clazz=KRROODPositions)

    subdiagram = diagram.to_subdiagram_without_inherited_associations(
        include_field_name=True
    )

    assert (
        outgoing_associations(diagram=subdiagram, clazz=subclass) == every - inherited
    )


# %% changing the relations


def test_an_added_relation_is_among_the_outgoing_relations(diagram):
    position = diagram.get_wrapped_class(clazz=KRROODPosition)
    diagram.get_out_edges(cls=position)
    relation = Inheritance(
        source=position,
        target=diagram.get_wrapped_class(clazz=DoubleKRROODPositionAggregator),
    )

    diagram.add_relation(relation=relation)

    assert relation in diagram.get_out_edges(cls=position)


def test_a_removed_relation_is_no_longer_among_the_outgoing_relations(diagram):
    position = diagram.get_wrapped_class(clazz=KRROODPosition)
    relation = Inheritance(
        source=position,
        target=diagram.get_wrapped_class(clazz=DoubleKRROODPositionAggregator),
    )
    diagram.add_relation(relation=relation)
    diagram.get_out_edges(cls=position)

    diagram.remove_relation(relation=relation)

    assert relation not in diagram.get_out_edges(cls=position)
