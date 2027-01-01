"""
The clauses that follow the selection in the sentence of a query.
"""

from __future__ import annotations

from dataclasses import dataclass


from krrood.entity_query_language.query.query import Query
from krrood.entity_query_language.verbalization.fragments.base import (
    VerbalizationFragment,
)
from krrood.entity_query_language.verbalization.fragments.features import (
    GrammaticalNumber,
)
from krrood.entity_query_language.verbalization.grammar.clauses.assembler import (
    GroupedByAssembler,
    HavingAssembler,
    OrderedByAssembler,
)
from krrood.entity_query_language.verbalization.grammar.conditions.placement import (
    as_subject_restrictions,
    RestrictionFragments,
)
from krrood.entity_query_language.verbalization.grammar.framework.phrase_rule import (
    RuleContext,
)
from krrood.entity_query_language.verbalization.grammar.query.planner import QueryPlan


@dataclass(kw_only=True)
class ClauseComposer:
    """
    The single place that knows *which* assembler renders a query/aggregation body's
    clauses — the subject restriction, GROUP BY, HAVING, ORDER BY — and *how* to call
    them.

    A body assembler asks the composer for a clause (a plan fact it legitimately knows
    it has) and decides its *placement* (selection modifier, block item, inline part) —
    its own structural form. It never names or constructs the per-clause assemblers
    itself.
    """

    context: RuleContext
    """
    The per-node context (recursion entry and microplanning services) the clause
    assemblers are built with.
    """

    def restriction(
        self, *, plan: QueryPlan, number: GrammaticalNumber = GrammaticalNumber.SINGULAR
    ) -> RestrictionFragments | None:
        """
        :param plan: The plan of the query whose WHERE to say.
        :param number: The number the restricted noun has — a plural one gives *"whose salaries
            are …"*.
        :return: The WHERE as pieces to place around the selection, or ``None`` when the query has
            no WHERE. A WHERE that restricts no selected noun is the residual as a whole.

        >>> robot = variable(Robot, [])
        >>> verbalize_expression(an(entity(robot).where(robot.battery > 50)))
        'Find a Robot whose battery is greater than 50'
        >>> verbalize_expression(an(entity(robot.name).where(robot.battery > 50)))
        'Find the name of a Robot such that the battery of the Robot is greater than 50'
        """
        if plan.where_condition is None:
            return None
        if plan.subject_restriction is None:
            return RestrictionFragments(
                residual=self.context.child(node=plan.where_condition)
            )
        return as_subject_restrictions(
            plan.subject_restriction.conditions, plan.subject, self.context, number
        )

    def grouped_by(self, *, node: Query) -> VerbalizationFragment | None:
        """:return: The *"grouped by …"* clause, or ``None`` when the query has no GROUP BY.

        It routes to the grouped-by assembler for the grouping span; in this fronted report that span
        surfaces as the leading *"For each department, report"* frame:

        >>> employee = variable(Employee, [])
        >>> verbalize_expression(
        ...     a(set_of(employee.department, sum(employee.salary)).grouped_by(employee.department))
        ... )
        'For each department, report the sum of salaries of Employees'
        """
        return GroupedByAssembler(context=self.context).clause(node=node)

    def having(self, *, node: Query) -> VerbalizationFragment | None:
        """:return: The trailing *"where …"* HAVING clause, or ``None`` when the query has no HAVING.

        It routes to the having assembler for the trailing *"where the sum is greater than 30000"*
        span. A grouped report fronts its HAVING onto the group key instead (*"For each department
        whose …"*), so this trailing form is used for a constrained aggregation scope.
        """
        return HavingAssembler(context=self.context).clause(query=node)

    def ordered_by(self, *, node: Query) -> VerbalizationFragment | None:
        """:return: The *"ordered by …"* clause, or ``None`` when the query has no ORDER BY.

        It routes to the ordered-by assembler, which contributes only the trailing *"ordered by their
        salaries from lowest to highest"* span after the *"Report Employees"* selection:

        >>> employee = variable(Employee, [])
        >>> verbalize_expression(an(entity(employee).ordered_by(variable=employee.salary)))
        'Report Employees ordered by their salaries from lowest to highest'
        """
        return OrderedByAssembler(context=self.context).clause(query=node)
