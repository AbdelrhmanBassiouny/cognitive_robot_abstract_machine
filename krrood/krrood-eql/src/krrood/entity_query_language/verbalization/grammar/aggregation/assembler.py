"""
The noun an aggregation used as a value reads as.
"""

from __future__ import annotations


from krrood.entity_query_language.query.query import Query
from krrood.entity_query_language.verbalization.fragments.base import (
    NounPhrase,
    PhraseFragment,
    RoleFragment,
    VerbalizationFragment,
)
from krrood.entity_query_language.verbalization.fragments.features import (
    Definiteness,
    GrammaticalNumber,
)
from krrood.entity_query_language.verbalization.grammar.framework.assembler import (
    Assembler,
)
from krrood.entity_query_language.verbalization.grammar.clauses.composer import (
    ClauseComposer,
)
from krrood.entity_query_language.verbalization.grammar.query.planner import (
    AggregationData,
    QueryPlan,
    QueryPlanner,
)
from krrood.entity_query_language.verbalization.vocabulary.english import (
    Aggregations,
    FallbackNouns,
    Keywords,
    Prepositions,
)


class AggregationValueAssembler(Assembler[Query, QueryPlan]):
    """
    Realise an aggregation value-subquery from its query plan — an aggregation used as a
    *value* (*"the maximum amount"*, or *"the sum of amounts among BankTransactions
    whose …"*).  The aggregate noun is composed with an optional *"among <plural source>
    [whose/such that] [having]"* scope.

    >>> verbalize_expression(an(entity(max(variable(BankTransaction, []).amount_details.amount))))
    'Find the maximum of the amount of the amount_details of a BankTransaction'

    Reference: :cite:t:`reiter2000building` — aggregation; :cite:t:`gatt2009simplenlg` — realisation.
    """

    planner = QueryPlanner

    def realize(self, *, node: Query, plan: QueryPlan) -> VerbalizationFragment:
        """
        :param node: The aggregation value-subquery.
        :param plan: The query plan.
        :return: The aggregate, followed by what restricts its population.

        >>> employee, robot = variable(Employee, []), variable(Robot, [])
        >>> verbalize_expression(an(entity(robot).where(
        ...     robot.battery == an(entity(count(employee)).where(employee.salary > 4)))))
        'Find a Robot whose battery is equal to the number of Employees whose salary is greater than 4'
        """
        if plan.aggregation_data.leaf is None:
            parts = [self.context.child(node=plan.aggregation_data.aggregator)]
        else:
            parts = self._attribute_aggregate(aggregation_data=plan.aggregation_data)

        composer = ClauseComposer(context=self.context)
        restriction = composer.restriction(plan=plan)
        if restriction is not None:
            parts.extend(restriction.modifiers(residual_keyword=Keywords.SUCH_THAT))
        having = composer.having(node=node)
        if having is not None:
            parts.append(having)
        return PhraseFragment(parts=parts)

    def _attribute_aggregate(
        self, *, aggregation_data: AggregationData
    ) -> list[VerbalizationFragment]:
        """
        :param aggregation_data: An aggregation over an attribute.
        :return: *"the <aggregation> <attribute>"*, followed by *"among <population>"* when the
            aggregation does not range over the whole population.

        >>> t1 = variable(BankTransaction, domain=None)
        >>> t2 = variable(BankTransaction, domain=None)
        >>> verbalize_expression(the(entity(t1).where(
        ...     t1.amount_details.amount == an(entity(max(t2.amount_details.amount)).where(
        ...         t2.booking_date < datetime.datetime(2024, 1, 1))))))
        'Find the unique BankTransaction such that the amount of its amount_details is equal to the maximum amount among BankTransactions whose booking_date is before January 1, 2024'
        """
        kind = Aggregations.for_aggregator(
            aggregator_type=type(aggregation_data.aggregator)
        )
        leaf = RoleFragment.for_attribute(
            owner=aggregation_data.leaf._owner_class_,
            attribute_name=aggregation_data.leaf._attribute_name_,
            number=kind.child_number,
        )
        aggregate = NounPhrase(
            head=kind.as_fragment(),
            definiteness=Definiteness.DEFINITE,
            modifiers=kind.compact_complement(leaf=leaf),
        )
        if not aggregation_data.is_constrained_or_grouped:
            return [aggregate]
        population = (
            self.context.child(
                node=aggregation_data.source, number=GrammaticalNumber.PLURAL
            )
            if aggregation_data.source is not None
            else FallbackNouns.ENTITY.plural_fragment()
        )
        return [aggregate, Prepositions.AMONG.as_fragment(), population]
