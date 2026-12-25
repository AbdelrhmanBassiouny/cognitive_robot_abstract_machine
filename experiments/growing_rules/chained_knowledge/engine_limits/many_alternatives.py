"""
Smallest program with many alternatives in one rule tree.

A tree of 50 rules gives the right answer. The larger one, 200 if no other number is
given, ends in a ``RecursionError``; the last rule should apply there too.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass

from krrood.entity_query_language.factories import add, entity
from krrood.entity_query_language.rdr.rule_tree import insert_alternative
from krrood.entity_query_language.rdr.single_class import EQLSingleClassRDR


@dataclass(kw_only=True, eq=False)
class NumberedCase:
    """
    A case with a number.
    """

    number: int
    """
    Its number.
    """

    applying_rule: int | None = None
    """
    The number of the rule that applies.
    """


def find_applying_rule(*, number_of_rules: int) -> int:
    """
    :param number_of_rules: How many rules stand one after the other in the tree.
    :return: What the tree concludes for the case to which only the last rule applies.
    """
    engine = EQLSingleClassRDR(
        case_type=NumberedCase, conclusion_attribute_name="applying_rule"
    )
    case = engine.case_variable
    engine.query = entity(case).where(case.number == 1)
    with engine.query:
        add(engine.conclusion_variable, 1)
    engine.query.build()
    for number in range(2, number_of_rules + 1):
        insert_alternative(
            engine.query._conditions_root_,
            case.number == number,
            engine.conclusion_variable,
            number,
        )
    return engine.classify(NumberedCase(number=number_of_rules))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("number_of_rules", type=int, nargs="?", default=200)
    larger = parser.parse_args().number_of_rules
    for size in (50, larger):
        print(f"{size} rules, should come out: {size}", flush=True)
        print("comes out:", find_applying_rule(number_of_rules=size), flush=True)
