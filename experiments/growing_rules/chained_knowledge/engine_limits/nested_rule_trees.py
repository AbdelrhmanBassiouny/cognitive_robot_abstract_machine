"""
Smallest program in which a rule tree asks another rule tree.

It prints what comes out, ``Ellipsis``, and what should come out, ``look closer``. No
error is raised.
"""

from __future__ import annotations

from dataclasses import dataclass

from krrood.entity_query_language.factories import add, and_, entity
from krrood.entity_query_language.rdr.single_class import EQLSingleClassRDR


@dataclass(kw_only=True, eq=False)
class CameraFailure:
    """
    A failure about which two rule trees conclude something.
    """

    cameras_apart: float
    """
    How far the places given by the two cameras differ, in millimetres.
    """

    fingers_off: float
    """
    How wrong the fingers are, in millimetres.
    """

    camera_moved: bool | None = None
    """
    What the inner tree concludes.
    """

    plan: str | None = None
    """
    What the outer tree concludes.
    """

    @property
    def camera_moved_by_rules(self) -> bool:
        """
        Whether the inner tree concludes that the camera moved.
        """
        return inner.classify(self) is True


inner = EQLSingleClassRDR(
    case_type=CameraFailure, conclusion_attribute_name="camera_moved"
)
inner.query = entity(inner.case_variable).where(inner.case_variable.cameras_apart > 9)
with inner.query:
    add(inner.conclusion_variable, True)
inner.query.build()

outer = EQLSingleClassRDR(case_type=CameraFailure, conclusion_attribute_name="plan")
outer.query = entity(outer.case_variable).where(
    and_(
        outer.case_variable.camera_moved_by_rules == True,  # noqa: E712
        outer.case_variable.fingers_off < 5,
    )
)
with outer.query:
    add(outer.conclusion_variable, "look closer")
outer.query.build()

if __name__ == "__main__":
    failure = CameraFailure(cameras_apart=12.0, fingers_off=1.0)
    print(
        "both conditions hold:", failure.camera_moved_by_rules, failure.fingers_off < 5
    )
    print("comes out:", outer.classify(failure))
    print("should come out: look closer")
