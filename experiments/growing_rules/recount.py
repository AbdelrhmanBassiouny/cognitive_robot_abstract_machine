"""
Works out again, with nothing but Python, which cases every accepted condition holds
for.

It reads the stored replies and the stored cases by itself and shares no code with the
rule engine or with the program that counted first.
"""

from __future__ import annotations

import ast
import gzip
import json
import operator
from dataclasses import dataclass
from pathlib import Path

from typing_extensions import Any

# %% one condition


@dataclass(kw_only=True)
class PlainReader:
    """
    Reads a condition for one case.
    """

    values: dict[str, Any]
    """
    What was measured, by the names conditions use, with names of endings as text.
    """

    def find_value(self, *, node: ast.expr) -> Any:
        """
        :param node: A part of a condition.
        :return: Its value, ``None`` when something in it is missing.
        """
        match node:
            case ast.Constant(value=value):
                return value
            case ast.UnaryOp(op=ast.USub(), operand=operand):
                return -self.find_value(node=operand)
            case ast.Attribute(value=ast.Name(id="case_variable"), attr=name):
                return self.values[name]
            case ast.Attribute(value=ast.Name(id="Ending"), attr=name):
                return name
            case ast.BinOp(left=left, op=calculation, right=right):
                first, second = self.find_value(node=left), self.find_value(node=right)
                if first is None or second is None:
                    return None
                return {
                    ast.Add: operator.add,
                    ast.Sub: operator.sub,
                    ast.Mult: operator.mul,
                    ast.Div: operator.truediv,
                }[type(calculation)](first, second)
        raise SystemExit(f"Not expected in a condition: {ast.dump(node)}")

    def holds(self, *, node: ast.expr) -> bool:
        """
        :param node: A condition.
        :return: Whether it holds. A comparison with something missing does not.
        """
        match node:
            case ast.Call(func=ast.Name(id="and_"), args=parts):
                return all(self.holds(node=part) for part in parts)
            case ast.Call(func=ast.Name(id="or_"), args=parts):
                return any(self.holds(node=part) for part in parts)
            case ast.Call(func=ast.Name(id="not_"), args=[part]):
                return not self.holds(node=part)
            case ast.Compare(
                left=left,
                ops=[ast.Eq() | ast.NotEq() as comparison],
                comparators=[ast.Constant(value=None)],
            ):
                missing = self.find_value(node=left) is None
                return missing == isinstance(comparison, ast.Eq)
            case ast.Compare(left=left, ops=[comparison], comparators=[right]):
                first, second = self.find_value(node=left), self.find_value(node=right)
                if first is None or second is None:
                    return False
                return {
                    ast.Eq: operator.eq,
                    ast.NotEq: operator.ne,
                    ast.Lt: operator.lt,
                    ast.LtE: operator.le,
                    ast.Gt: operator.gt,
                    ast.GtE: operator.ge,
                }[type(comparison)](first, second)
        raise SystemExit(f"Not expected in a condition: {ast.dump(node)}")


# %% the stored files


def read_measured_values(*, stored: dict[str, Any]) -> dict[str, Any]:
    """
    :param stored: A case as it is stored.
    :return: Its values by the names conditions use, rounded as the rules see them.
    """
    measured, tests = stored["measurements"], stored["tests"]
    numbers = {
        "cup_seen_at_x": measured.get("fixed_camera_x_mm"),
        "cup_seen_at_y": measured.get("fixed_camera_y_mm"),
        "arm_shaking": measured.get("wrist_shaking_n"),
        "height_when_touched": measured.get("height_when_touched_mm"),
        "opening_after_closing": measured.get("opening_after_closing_mm"),
        "load_after_lift": measured.get("load_after_lift_n"),
        "opening_after_lift": measured.get("opening_after_lift_mm"),
        "height_when_put_down": measured.get("height_when_put_down_mm"),
        "cameras_apart": tests["compare_cameras"].get("cameras_apart_mm"),
        "fingers_off": tests["touch_post"].get("fingers_off_mm"),
        "shaking_after_swing": tests["shake_arm"].get("wrist_shaking_after_swing_n"),
        "height_on_place": tests["look_at_place"].get("height_on_place_1_mm"),
        "load_in_small_lift": tests["small_lift"].get("load_n"),
        "opening_change_in_small_lift": tests["small_lift"].get("opening_change_mm"),
    }
    ending = {
        "touched something on the way to the object": "TOUCHED_ON_THE_WAY",
        "the fingers closed on nothing": "CLOSED_ON_NOTHING",
        "the object slid out of the fingers": "SLID_OUT",
        "everything seemed to go as planned": "SEEMED_FINE",
    }[stored["symptom"]]
    return {"ending": ending} | {
        name: None if number is None else round(number, 1)
        for name, number in numbers.items()
    }


if __name__ == "__main__":
    results = Path(__file__).parent / "results"
    cases = [
        read_measured_values(stored=stored)
        for stored in json.loads(
            gzip.decompress((results / "practice_cases.json.gz").read_bytes())
        )
    ]
    for path in sorted(results.glob("question_step*.json.gz")):
        lines = gzip.decompress(path.read_bytes()).decode().splitlines()
        accepted = [
            answer
            for answer in map(json.loads, lines)
            if "dialogue" in answer and answer["holds_for"]
        ]
        different = 0
        for answer in accepted:
            reply = answer["raw_replies"][-1]
            said = json.loads(reply[reply.index("{") : reply.rindex("}") + 1])
            condition = ast.parse(said["condition"], mode="eval").body
            holds_for = [
                PlainReader(values=case).holds(node=condition) for case in cases
            ]
            different += holds_for != answer["holds_for"]
        print(
            f"{path.name}: {len(accepted)} accepted conditions, "
            f"{different} counted differently"
        )
