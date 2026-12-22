"""
What the robot's own record of a run shows, as a few numbers and as text.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np

from robot import Robot, Step, StepRecord, reference_plan

# %% numbers


@dataclass(kw_only=True)
class Evidence:
    """
    The effects a robot observed in one run; nothing here comes from the true state.

    A length is in metres and a force in newtons; an unobserved one is -1.
    """

    plan_differs: float
    """
    1 if the performed steps are not those of the reference plan in its order.
    """

    lag_above_object: float
    """
    The distance between command and measurement at the end of moving above the can,
    where nothing touches the hand.
    """

    commanded_closing_width: float
    """
    The narrowest finger opening it commanded.
    """

    opening_after_closing: float
    """
    The measured opening once the fingers had closed.
    """

    closing_still_moving: float
    """
    How much the opening still changed over the last 0.4 s of closing.
    """

    opening_after_lift: float
    """
    The measured opening at the end of the lift.
    """

    opening_after_transfer: float
    """
    The measured opening at the end of the transfer.
    """

    load_after_lift: float
    """
    The mean downward load on the wrist at the end of the lift.
    """

    largest_load_while_held: float
    """
    The largest load, averaged over 0.15 s, while the fingers stood apart in the air.
    """

    contact_while_descending: float
    """
    The largest upward force on the wrist while descending.
    """

    shift_before_descending: float
    """
    How far the can moved between the first and the second look.
    """

    shift_after_grasping: float
    """
    How far the can moved to the side between the second look and the one after the
    lift.
    """

    rise_with_lift: float
    """
    How far the can rose between the second look and the one after the lift.
    """

    seen_after_lift: float
    """
    1 if the fixed camera saw the can after the lift, else 0.
    """

    seen_at_the_end: float
    """
    1 if the fixed camera saw the can at the end, else 0.
    """

    final_distance_to_goal: float
    """
    The sideways distance between the last look and the middle of the goal compartment.
    """

    @classmethod
    def from_robot(cls, *, robot: Robot) -> Evidence:
        """
        :param robot: A robot that performed its plan.
        :return: What its record shows.
        """
        records = {record.step: record for record in robot.records}
        looks = {
            step: records[step].detection.position
            for step in (Step.LOOK, Step.LOOK_AGAIN, Step.LOOK_LIFTED, Step.LOOK_PLACED)
            if step in records and records[step].detection is not None
        }

        def opening(step: Step) -> float:
            if step not in records or not records[step].readings:
                return -1.0
            return mean_of_last(records[step], count=5, read="measured_opening")

        def shift(first: Step, second: Step) -> float:
            if first not in looks or second not in looks:
                return -1.0
            return float(np.linalg.norm((looks[second] - looks[first])[:2]))

        moving = records.get(Step.MOVE_ABOVE)
        closing = records.get(Step.CLOSE)
        descending = records.get(Step.DESCEND)
        both_looks = Step.LOOK_AGAIN in looks and Step.LOOK_LIFTED in looks
        return cls(
            plan_differs=float(list(robot.settings.plan) != reference_plan()),
            lag_above_object=(
                float(
                    np.linalg.norm(
                        moving.readings[-1].commanded_position
                        - moving.readings[-1].measured_position
                    )
                )
                if moving and moving.readings
                else -1.0
            ),
            commanded_closing_width=min(
                reading.commanded_opening
                for record in robot.records
                for reading in record.readings
            )
            if any(record.readings for record in robot.records)
            else -1.0,
            opening_after_closing=opening(Step.CLOSE),
            closing_still_moving=(
                float(
                    closing.readings[-8].measured_opening
                    - closing.readings[-1].measured_opening
                )
                if closing and closing.readings
                else -1.0
            ),
            opening_after_lift=opening(Step.LIFT),
            opening_after_transfer=opening(Step.TRANSFER),
            load_after_lift=(
                float(
                    np.mean(
                        [
                            reading.wrist_force[2]
                            for reading in records[Step.LIFT].readings[-8:]
                        ]
                    )
                )
                if Step.LIFT in records and records[Step.LIFT].readings
                else -1.0
            ),
            largest_load_while_held=largest_load_while_held(records),
            contact_while_descending=(
                float(max(-reading.wrist_force[2] for reading in descending.readings))
                if descending and descending.readings
                else -1.0
            ),
            shift_before_descending=shift(Step.LOOK, Step.LOOK_AGAIN),
            shift_after_grasping=shift(Step.LOOK_AGAIN, Step.LOOK_LIFTED),
            rise_with_lift=(
                float(looks[Step.LOOK_LIFTED][2] - looks[Step.LOOK_AGAIN][2])
                if both_looks
                else -1.0
            ),
            seen_after_lift=float(Step.LOOK_LIFTED in looks),
            seen_at_the_end=float(Step.LOOK_PLACED in looks),
            final_distance_to_goal=(
                float(
                    np.linalg.norm(
                        (looks[Step.LOOK_PLACED] - robot.placing_position)[:2]
                    )
                )
                if Step.LOOK_PLACED in looks
                else -1.0
            ),
        )

    def to_dictionary(self) -> dict[str, float]:
        """
        :return: The numbers by name, rounded for storage.
        """
        return {name: round(float(value), 4) for name, value in asdict(self).items()}


def mean_of_last(record: StepRecord, *, count: int, read: str) -> float:
    """
    :param record: A step's record.
    :param count: How many of its last readings to average.
    :param read: The name of the reading's field.
    :return: Their mean.
    """
    return float(np.mean([vars(reading)[read] for reading in record.readings[-count:]]))


def largest_load_while_held(records: dict[str, StepRecord]) -> float:
    """
    :param records: The records of a run by step.
    :return: The largest load during the lift and the transfer while the fingers stood
        at least 3 cm apart, averaged over three readings; -1 if they never did.
    """
    loads = [
        reading.wrist_force[2]
        for step in (Step.LIFT, Step.TRANSFER)
        if step in records and Step.CLOSE in records
        for reading in records[step].readings
        if reading.measured_opening > 0.03
    ]
    if len(loads) < 3:
        return -1.0
    return float(np.max(np.convolve(loads, np.ones(3) / 3, mode="valid")))


# %% text


def describe_trace(*, robot: Robot, samples_per_step: int = 5) -> str:
    """
    :param robot: A robot that performed its plan.
    :param samples_per_step: How many readings to print per step.
    :return: Its record as text, in centimetres and newtons.
    """

    def centimetres(position: np.ndarray) -> str:
        return "(" + ", ".join(f"{value * 100:6.1f}" for value in position) + ")"

    lines = []
    for record in robot.records:
        if record.step in tuple(Step) and record.step.startswith("look"):
            seen = (
                f"camera reports the can at {centimetres(record.detection.position)}"
                if record.detection
                else "camera reports no can"
            )
            lines.append(f"STEP {record.step}: {seen}")
            continue
        lines.append(f"STEP {record.step}:")
        chosen = np.unique(
            np.linspace(0, len(record.readings) - 1, samples_per_step).astype(int)
        )
        lines.extend(
            f"  t={reading.time:5.2f}s commanded={centimetres(reading.commanded_position)}"
            f" measured={centimetres(reading.measured_position)}"
            f" opening_commanded={reading.commanded_opening * 100:.1f}"
            f" opening_measured={reading.measured_opening * 100:.1f}"
            f" wrist_load=({', '.join(f'{force:.1f}' for force in reading.wrist_force)})"
            for reading in (record.readings[index] for index in chosen)
        )
    return "\n".join(lines)
