from __future__ import annotations

from krrood.symbol_graph.symbol_graph import SymbolGraph
from ..dataset.role_and_ontology.university_ontology_like_classes import (
    Company,
    Person,
    CEOAsFirstRole,
    RepresentativeAsSecondRole,
    DelegateAsThirdRole,
    Country,
)

SymbolGraph().clear()
SymbolGraph()


def test_set_non_container_property():
    company = Company(name="BassCo")
    person1 = Person(name="Bass1")

    person1.works_for = company
    assert person1.works_for == company
    assert person1 in company.members

    person2 = Person(name="Bass2")
    another_company = Company(name="AnotherBassCo")
    person2.works_for = another_company
    assert person2.works_for == another_company
    assert person2 in another_company.members
    assert person2 not in company.members


def test_set_container_property():
    company = Company(name="BassCo")
    company2 = Company(name="AnotherBassCo")
    person1 = Person(name="Bass1")
    person2 = Person(name="Bass2")

    # test direct setting of a set
    company.members = {person1, person2}
    assert person1 in company.members
    assert person2 in company.members
    assert company in person1.member_of
    assert company in person2.member_of
    assert person1.works_for != company
    assert person2.works_for != company

    person1.member_of.append(company2)
    assert company2 in person1.member_of
    assert person1 in company2.members
    assert person1.works_for != company2


def test_setting_a_role_affects_role_taker():
    company = Company(name="BassCo")
    person1 = Person(name="Bass1")
    ceo1 = CEOAsFirstRole(associated_object=person1)

    ceo1.head_of = company
    assert ceo1.head_of == company
    assert ceo1.associated_object.works_for == company
    assert ceo1 in company.members
    assert company in ceo1.associated_object.member_of


def test_transitive_property():
    company = Company(name="BassCo")
    company2 = Company(name="AnotherBassCo")
    company3 = Company(name="ThirdBassCo")
    company4 = Company(name="FourthBassCo")

    company4.sub_organization_of = company3
    company3.sub_organization_of = company2
    company2.sub_organization_of = company

    assert company in company3.sub_organization_of
    assert company2 in company4.sub_organization_of
    assert company in company4.sub_organization_of


# %% assigning a container


def test_assigning_a_container_to_its_own_field_keeps_its_values():
    person = Person(name="Bass1")
    company = Company(name="BassCo", members={person})

    company.members = company.members

    assert set(company.members) == {person}


def test_updating_a_set_in_place_adds_the_values_and_their_relations():
    person1 = Person(name="Bass1")
    person2 = Person(name="Bass2")
    company = Company(name="BassCo", members={person1})

    company.members |= {person2}

    assert set(company.members) == {person1, person2}
    assert list(person2.member_of) == [company]


def test_extending_a_list_in_place_adds_the_values_and_their_relations():
    company1 = Company(name="BassCo")
    company2 = Company(name="AnotherBassCo")
    person = Person(name="Bass1", member_of=[company1])

    person.member_of += [company2]

    assert list(person.member_of) == [company1, company2]
    assert set(company2.members) == {person}


def test_an_instance_created_with_the_container_of_another_gets_its_own():
    person1 = Person(name="Bass1")
    person2 = Person(name="Bass2")
    company = Company(name="BassCo", members={person1})

    other_company = Company(name="AnotherBassCo", members=company.members)
    other_company.members.add(person2)

    assert set(company.members) == {person1}
    assert set(other_company.members) == {person1, person2}


def test_assigning_a_list_keeps_its_order():
    companies = [Company(name=f"BassCo {index}") for index in range(10)]
    person = Person(name="Bass1")

    person.member_of = companies

    assert list(person.member_of) == companies


def test_assigning_a_list_adds_an_item_implied_by_an_earlier_one_once():
    parent = Company(name="ParentBassCo")
    company = Company(name="BassCo", sub_organization_of=[parent])
    subsidiary = Company(name="SubsidiaryBassCo")

    subsidiary.sub_organization_of = [company, parent]

    assert list(subsidiary.sub_organization_of) == [company, parent]
