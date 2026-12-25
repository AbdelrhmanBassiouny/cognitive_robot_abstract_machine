"""
Tests for
:meth:`krrood.entity_query_language.rdr.serialization.RippleDownRulesSerializer.to_source`, on rule
trees built from core EQL primitives and a stand-in for the parts of
:class:`EQLSingleClassRDR` it reads.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass, field, make_dataclass
from enum import Enum

import pytest
from typing_extensions import Any, Callable, Optional

from krrood.code_generation.function_case import FunctionCaseGenerator
from krrood.entity_query_language import factories
from krrood.entity_query_language.core.base_expressions import SymbolicExpression
from krrood.entity_query_language.core.variable import Variable
from krrood.entity_query_language.factories import (
    add,
    alternative,
    entity,
    next_rule,
    refinement,
    variable,
)
from krrood.entity_query_language.query.query import Query
from krrood.entity_query_language.rdr.backward_inference import (
    get_conclusion_sufficient_conditions_from_a_rule_tree,
)
from krrood.entity_query_language.rdr.corner_case import CornerCaseStore
from krrood.entity_query_language.rdr.exceptions import (
    EmptyRuleTreeError,
    RuleTreeNotWritableInBlocks,
)
from krrood.entity_query_language.rdr.function_case import FunctionCase
from krrood.entity_query_language.rdr.serialization import (
    RippleDownRulesModuleAttribute,
    RippleDownRulesSerializer,
)
from krrood.entity_query_language.rules.conclusion_selector import (
    Alternative,
    ConclusionSelector,
    Refinement,
)
from krrood.entity_query_language.rules.decomposition import DecomposedRuleTree

from ..test_eql.test_core.test_rule_tree_decomposition import LabelledThing


class Species(Enum):
    MAMMAL = "mammal"
    BIRD = "bird"


@dataclass(unsafe_hash=True, kw_only=True)
class Animal:
    """
    Minimal RDR classification target used only by this test module.
    """

    name: str
    has_fur: bool = False
    can_fly: bool = False
    habitat: Species | None = None
    """
    Where the animal lives, if known.
    """


CaseTypeNamedLikeAFactory = make_dataclass(
    factories.entity.__name__.capitalize(),
    [
        ("has_fur", bool, field(default=False)),
        ("species", Optional[Species], field(default=None)),
    ],
    unsafe_hash=True,
    kw_only=True,
)
"""
A case type whose lower-camel-case name is the name of a factory every generated module
calls. It is built under the factory's own name, so no class of that name stands in this
module.
"""


@dataclass(kw_only=True)
class _SerializableRuleTree:
    """
    Minimal stand-in for the :class:`EQLSingleClassRDR` attributes
    :class:`RippleDownRulesSerializer` reads.
    """

    query: Any
    case_type: type
    case_variable: Any
    conclusion_attribute_name: str
    corner_cases: CornerCaseStore = field(default_factory=CornerCaseStore)


def _flat_tree_rdr():
    animal = variable(Animal, domain=[])
    query = entity(animal).where(animal.has_fur == True)
    with query:
        add(animal.species, Species.MAMMAL)
        with refinement(animal.can_fly == True):
            add(animal.species, Species.BIRD)
    query.build()
    return _SerializableRuleTree(
        query=query,
        case_type=Animal,
        case_variable=animal,
        conclusion_attribute_name="species",
    )


def _alternative_chain_rdr():
    animal = variable(Animal, domain=[])
    query = entity(animal).where(animal.has_fur == True)
    with query:
        add(animal.species, Species.MAMMAL)
        with alternative(animal.can_fly == True):
            add(animal.species, Species.BIRD)
    query.build()
    return _SerializableRuleTree(
        query=query,
        case_type=Animal,
        case_variable=animal,
        conclusion_attribute_name="species",
    )


def _tree_without_a_condition_rdr() -> _SerializableRuleTree:
    """
    A rule tree whose first rule holds for every animal, with a refinement of it.
    """
    animal = variable(Animal, domain=[])
    query = entity(animal)
    with query:
        add(animal.species, Species.MAMMAL)
        with refinement(animal.can_fly == True):
            add(animal.species, Species.BIRD)
    return _SerializableRuleTree(
        query=query,
        case_type=Animal,
        case_variable=animal,
        conclusion_attribute_name="species",
    )


def _tree_with_next_rules_rdr() -> _SerializableRuleTree:
    """
    A rule tree with a refinement and an alternative before two next rules, the first of
    which is refined, while both have an alternative, in and after their block. The last
    branch refines the first rule.
    """
    thing = variable(LabelledThing, domain=[])
    query = entity(thing).where(thing.size > 2)
    with query:
        add(thing.label, "large")
        with refinement(thing.size > 7):
            add(thing.label, "huge")
        with alternative(thing.size > 1):
            add(thing.label, "medium")
        with next_rule(thing.size > 0):
            add(thing.label, "positive")
            with refinement(thing.size == 5):
                add(thing.label, "five")
            with alternative(thing.size > -1):
                add(thing.label, "zero")
        with next_rule(thing.size < 4):
            add(thing.label, "below four")
        with alternative(thing.size > 6):
            add(thing.label, "above six")
        with refinement(thing.size == 3):
            add(thing.label, "three")
    query.build()
    return _SerializableRuleTree(
        query=query,
        case_type=LabelledThing,
        case_variable=thing,
        conclusion_attribute_name="label",
    )


def _factory_named_case_type_rdr():
    """
    A one-rule tree over :data:`CaseTypeNamedLikeAFactory`, whose case variable's natural
    name is the name of a factory.
    """
    case = variable(CaseTypeNamedLikeAFactory, domain=[])
    query = entity(case).where(case.has_fur == True)
    with query:
        add(case.species, Species.MAMMAL)
    query.build()
    return _SerializableRuleTree(
        query=query,
        case_type=CaseTypeNamedLikeAFactory,
        case_variable=case,
        conclusion_attribute_name="species",
    )


def _exec_generated_module(source: str, local_names: dict | None = None) -> dict:
    """
    Execute generated source in a fresh namespace, as the real module loader would.

    :param source: The generated module.
    :param local_names: Names the module uses without importing, such as a case type
        defined in the same file.
    """
    namespace: dict = dict(local_names or {})
    exec(compile(source, "<generated>", "exec"), namespace)
    return namespace


# %% RippleDownRulesSerializer.to_source: structure of the generated source


def test_generated_source_rebuilds_an_equivalent_rule_tree():
    """
    The generated module defines the attributes loading reads, with the RDR's values.
    """
    source = RippleDownRulesSerializer(rdr=_flat_tree_rdr()).to_source()

    namespace = _exec_generated_module(source)

    assert namespace[RippleDownRulesModuleAttribute.CASE_TYPE] is Animal
    assert namespace[RippleDownRulesModuleAttribute.CONCLUSION_ATTRIBUTE] == "species"
    assert namespace[RippleDownRulesModuleAttribute.CORNER_CASES] == {}


def test_generated_tree_has_the_same_backward_inference_knowledge_as_the_original():
    """
    Backward inference finds as many sufficient conditions in the rebuilt tree as in the
    original.
    """
    original = _flat_tree_rdr()
    source = RippleDownRulesSerializer(rdr=original).to_source()
    namespace = _exec_generated_module(source)
    rebuilt_root = namespace[RippleDownRulesModuleAttribute.QUERY]._conditions_root_

    original_root = original.query._conditions_root_
    for value in (Species.MAMMAL, Species.BIRD):
        original_knowledge = get_conclusion_sufficient_conditions_from_a_rule_tree(
            original_root, value
        )
        rebuilt_knowledge = get_conclusion_sufficient_conditions_from_a_rule_tree(
            rebuilt_root, value
        )
        assert rebuilt_knowledge.is_satisfiable() == original_knowledge.is_satisfiable()
        assert len(rebuilt_knowledge.sufficient_condition_sets) == len(
            original_knowledge.sufficient_condition_sets
        )


def test_generated_tree_evaluates_a_bird_case_the_same_as_the_original():
    """
    A case the refinement concludes for satisfies the rebuilt tree's condition for that
    conclusion.
    """
    original = _flat_tree_rdr()
    source = RippleDownRulesSerializer(rdr=original).to_source()
    namespace = _exec_generated_module(source)
    rebuilt_variable = namespace[RippleDownRulesModuleAttribute.CASE_VARIABLE]
    rebuilt_root = namespace[RippleDownRulesModuleAttribute.QUERY]._conditions_root_

    bat = Animal(name="bat", has_fur=True, can_fly=True)
    knowledge = get_conclusion_sufficient_conditions_from_a_rule_tree(
        rebuilt_root, Species.BIRD
    )
    assert knowledge.sufficient_condition_sets[0].evaluate_against(
        shared_variable=rebuilt_variable, case=bat
    )


def _species_concluded_for(root, case_variable, case) -> set[Species]:
    """
    The conclusions whose sufficient conditions the case satisfies in the rule tree.
    """
    concluded = set()
    for value in Species:
        knowledge = get_conclusion_sufficient_conditions_from_a_rule_tree(root, value)
        if any(
            condition_set.evaluate_against(shared_variable=case_variable, case=case)
            for condition_set in knowledge.sufficient_condition_sets
        ):
            concluded.add(value)
    return concluded


@pytest.mark.parametrize(
    "rdr_factory",
    [_flat_tree_rdr, _alternative_chain_rdr, _tree_without_a_condition_rdr],
)
@pytest.mark.parametrize("has_fur", [False, True])
@pytest.mark.parametrize("can_fly", [False, True])
def test_generated_tree_concludes_the_same_as_the_original_for_every_case(
    rdr_factory, has_fur, can_fly
):
    """
    Whatever case is given, the rebuilt tree concludes exactly what the original does.
    """
    original = rdr_factory()
    namespace = _exec_generated_module(
        RippleDownRulesSerializer(rdr=original).to_source()
    )
    case = Animal(name="subject", has_fur=has_fur, can_fly=can_fly)

    original_conclusions = _species_concluded_for(
        original.query._conditions_root_, original.case_variable, case
    )
    rebuilt_conclusions = _species_concluded_for(
        namespace[RippleDownRulesModuleAttribute.QUERY]._conditions_root_,
        namespace[RippleDownRulesModuleAttribute.CASE_VARIABLE],
        case,
    )

    assert rebuilt_conclusions == original_conclusions


def _concluded_labels(
    *, query: Query, case_variable: Variable, things: list[LabelledThing]
) -> list[tuple[int, str]]:
    """
    The size of the thing and the label of every conclusion the rules of the query draw
    for the things, in the order they are drawn.
    """
    case_variable._update_domain_(domain=things)
    return [
        (
            result.bindings[case_variable._id_].size,
            result.bindings[case_variable.label._id_],
        )
        for result in query._conditions_root_._evaluate_()
        if result.is_true and case_variable.label._id_ in result.bindings
    ]


def test_generated_tree_with_next_rules_gives_the_same_answers_as_the_original():
    """
    The rules of the rebuilt tree draw every conclusion the original ones draw, in the
    same order.
    """
    original = _tree_with_next_rules_rdr()
    namespace = _exec_generated_module(
        RippleDownRulesSerializer(rdr=original).to_source()
    )
    things = [LabelledThing(size=size) for size in range(10)]

    labels = _concluded_labels(
        query=namespace[RippleDownRulesModuleAttribute.QUERY],
        case_variable=namespace[RippleDownRulesModuleAttribute.CASE_VARIABLE],
        things=things,
    )

    assert labels == _concluded_labels(
        query=original.query, case_variable=original.case_variable, things=things
    )


@pytest.mark.parametrize(
    ("earlier_branch", "selector_type"),
    [(next_rule, Alternative), (alternative, Refinement)],
)
def test_branch_of_all_earlier_rules_is_refused(
    earlier_branch: Callable[..., SymbolicExpression],
    selector_type: type[ConclusionSelector],
):
    """
    A branch attached to the whole tree has no block it could be written in, so it is
    not written as a branch of one rule.
    """
    thing = variable(LabelledThing, domain=[])
    query = entity(thing).where(thing.size > 2)
    with query:
        add(thing.label, "large")
        with earlier_branch(thing.size > 1):
            add(thing.label, "medium")
    with selector_type.insert_at(thing.size > 0, anchor=query._conditions_root_):
        add(thing.label, "small")
    rule_tree = _SerializableRuleTree(
        query=query,
        case_type=LabelledThing,
        case_variable=thing,
        conclusion_attribute_name="label",
    )

    with pytest.raises(RuleTreeNotWritableInBlocks):
        RippleDownRulesSerializer(rdr=rule_tree).to_source()


def test_a_case_type_named_like_a_factory_does_not_shadow_the_factory():
    """
    The case variable never takes the name of a factory the module calls.
    """
    original = _factory_named_case_type_rdr()
    case_type = CaseTypeNamedLikeAFactory

    namespace = _exec_generated_module(
        RippleDownRulesSerializer(rdr=original).to_source(case_type_is_local=True),
        {case_type.__name__: case_type},
    )

    assert namespace[RippleDownRulesModuleAttribute.CASE_TYPE] is case_type
    assert _species_concluded_for(
        namespace[RippleDownRulesModuleAttribute.QUERY]._conditions_root_,
        namespace[RippleDownRulesModuleAttribute.CASE_VARIABLE],
        case_type(has_fur=True),
    ) == {Species.MAMMAL}


def test_raises_when_the_rdr_has_no_rules():
    """
    An RDR without rules has nothing to write.
    """
    empty_rdr = _SerializableRuleTree(
        query=None,
        case_type=Animal,
        case_variable=variable(Animal, domain=[]),
        conclusion_attribute_name="species",
    )

    with pytest.raises(EmptyRuleTreeError):
        RippleDownRulesSerializer(rdr=empty_rdr).to_source()


def test_generated_source_rebuilds_an_equivalent_alternative_chain():
    """
    An alternative chain rebuilds with the same backward-inference knowledge.
    """
    original = _alternative_chain_rdr()
    source = RippleDownRulesSerializer(rdr=original).to_source()
    namespace = _exec_generated_module(source)
    rebuilt_root = namespace[RippleDownRulesModuleAttribute.QUERY]._conditions_root_

    original_root = original.query._conditions_root_
    for value in (Species.MAMMAL, Species.BIRD):
        original_knowledge = get_conclusion_sufficient_conditions_from_a_rule_tree(
            original_root, value
        )
        rebuilt_knowledge = get_conclusion_sufficient_conditions_from_a_rule_tree(
            rebuilt_root, value
        )
        assert rebuilt_knowledge.is_satisfiable() == original_knowledge.is_satisfiable()
        assert len(rebuilt_knowledge.sufficient_condition_sets) == len(
            original_knowledge.sufficient_condition_sets
        )


def _template_docstring() -> str:
    """
    The docstring the module template opens with, read through the same constants that
    locate it for rendering.

    Everything from the first placeholder on is dropped, since a Jinja template is not
    parseable Python.
    """
    template_source = (
        RippleDownRulesSerializer.templates_directory
        / RippleDownRulesSerializer.module_template_name
    ).read_text()
    return ast.get_docstring(ast.parse(template_source[: template_source.index("{{")]))


# %% RippleDownRulesSerializer.to_source: the generated module states how it may be edited


def test_generated_source_opens_with_the_template_docstring():
    """
    The header telling a reader how a generated module may be edited reaches the output,
    rather than only living in the template.
    """
    source = RippleDownRulesSerializer(rdr=_flat_tree_rdr()).to_source()

    assert ast.get_docstring(ast.parse(source)) == _template_docstring()


def test_generated_source_imports_only_the_factories_it_calls():
    """
    A flat tree of refinements imports no factory it does not call, such as
    :func:`~krrood.entity_query_language.factories.alternative`.
    """
    source = RippleDownRulesSerializer(rdr=_flat_tree_rdr()).to_source()

    imported_factory_names = {
        imported.name
        for statement in ast.parse(source).body
        if isinstance(statement, ast.ImportFrom)
        and statement.module == factories.__name__
        for imported in statement.names
    }
    assert imported_factory_names == {
        factory.__name__ for factory in (variable, entity, add, refinement)
    }


# %% RippleDownRulesSerializer.to_source: corner cases are embedded in the generated source


def test_recorded_corner_case_is_embedded_in_the_generated_source():
    """
    A recorded corner case is part of the generated module.
    """
    rdr = _flat_tree_rdr()
    rule_node = DecomposedRuleTree.from_condition(
        condition=rdr.query._conditions_root_
    ).rule_conditions()[0]
    corner_case = Animal(name="cat", has_fur=True, can_fly=False)
    rdr.corner_cases.record_corner_case(node=rule_node, case=corner_case)

    source = RippleDownRulesSerializer(rdr=rdr).to_source()
    namespace = _exec_generated_module(source)

    assert (
        corner_case in namespace[RippleDownRulesModuleAttribute.CORNER_CASES].values()
    )


def test_recorded_corner_case_with_an_enum_field_round_trips_through_the_generated_source():
    """
    A corner case with an enum field evaluates back to an equal case.
    """
    rdr = _flat_tree_rdr()
    rule_node = DecomposedRuleTree.from_condition(
        condition=rdr.query._conditions_root_
    ).rule_conditions()[0]
    corner_case = Animal(
        name="cat", has_fur=True, can_fly=False, habitat=Species.MAMMAL
    )
    rdr.corner_cases.record_corner_case(node=rule_node, case=corner_case)

    source = RippleDownRulesSerializer(rdr=rdr).to_source()
    namespace = _exec_generated_module(source)

    assert (
        corner_case in namespace[RippleDownRulesModuleAttribute.CORNER_CASES].values()
    )


# %% RippleDownRulesSerializer.save_with_case


def bird_risk(name: str) -> float:
    """A function whose calls a function-case RDR classifies."""
    return 0.0


@dataclass(kw_only=True)
class BirdRiskCase(FunctionCase):
    """The case type of an RDR over calls of :func:`bird_risk`."""

    name: str
    """The ``name`` argument of the call."""

    _output: float | None = None
    """The value the call returns."""


BirdRiskCase.function = bird_risk


def _function_case_rdr():
    """An RDR over :class:`BirdRiskCase` with one rule."""
    case = variable(BirdRiskCase, domain=[])
    query = entity(case).where(case.name == "sparrow")
    with query:
        add(case._output, 1.0)
    query.build()
    return _SerializableRuleTree(query, BirdRiskCase, case, "_output")


def test_save_with_case_writes_the_case_class_before_the_rules(tmp_path):
    """A function-case RDR's file defines its case class, then the rule tree
    that uses the class without importing it."""
    rdr = _function_case_rdr()
    path = tmp_path / "bird_risk_rdr.py"

    source = RippleDownRulesSerializer(rdr=rdr).save_with_case(path=str(path))

    serializer = RippleDownRulesSerializer(rdr=rdr)
    assert source == (
        FunctionCaseGenerator().generate(
            function=bird_risk, class_name=BirdRiskCase.__name__
        )
        + RippleDownRulesSerializer.case_class_and_rules_separator
        + serializer.to_source(case_type_is_local=True)
    )
    assert path.read_text() == source


def test_save_with_case_writes_the_plain_module_for_another_case_type(tmp_path):
    """An RDR whose case type is no function case is saved as by
    :meth:`RippleDownRulesSerializer.save`."""
    rdr = _flat_tree_rdr()
    path = tmp_path / "animal_rdr.py"

    source = RippleDownRulesSerializer(rdr=rdr).save_with_case(path=str(path))

    assert source == RippleDownRulesSerializer(rdr=rdr).to_source()
    assert path.read_text() == source
