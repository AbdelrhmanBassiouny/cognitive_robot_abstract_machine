"""
Compares the alarms of a solution with what is really wrong.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from functools import cached_property

from answers import Alarm
from truth import Fault

# %% one alarm and one fault


class AlarmVerdict(StrEnum):
    """
    What an alarm is worth.
    """

    FINDS = "finds"
    """
    It names both ends of a planted fault that no alarm before it named.
    """

    AGAIN = "again"
    """
    It names a planted fault that was found already.
    """

    TRUE_ANYWAY = "true anyway"
    """
    It names something that only follows from a planted fault; it counts neither way.
    """

    FALSE = "false"
    """
    Nothing is wrong with the entries it names.
    """

    TOO_LONG = "too long"
    """
    It names more entries than an alarm may; it counts as a false one.
    """


@dataclass(kw_only=True, frozen=True)
class JudgedAlarm:
    """
    An alarm with its verdict.
    """

    alarm: Alarm
    """
    The alarm.
    """

    verdict: AlarmVerdict
    """
    What it is worth.
    """

    faults: tuple[Fault, ...] = ()
    """
    The planted faults whose ends it names.
    """

    @property
    def is_false(self) -> bool:
        """
        Whether it counts against the solution.
        """
        return self.verdict in (AlarmVerdict.FALSE, AlarmVerdict.TOO_LONG)


@dataclass(kw_only=True, frozen=True)
class JudgedFault:
    """
    A planted fault with the alarm that found it.
    """

    fault: Fault
    """
    The fault.
    """

    alarm: Alarm | None
    """
    The alarm, ``None`` when the fault was missed.
    """

    @property
    def is_whole_chain_named(self) -> bool:
        """
        Whether the alarm names every entry that is needed to see the fault.
        """
        return self.alarm is not None and self.fault.entries <= self.alarm.entries

    @property
    def is_kind_named(self) -> bool:
        """
        Whether the alarm names the right kind.
        """
        return self.alarm is not None and self.fault.kind is self.alarm.kind


# %% all together


@dataclass(kw_only=True)
class AlarmJudge:
    """
    Judges every alarm of a solution for one lot at one size.
    """

    planted: list[Fault]
    """
    The planted faults.
    """

    everything: list[Fault]
    """
    Everything that is wrong, also what only follows from a planted fault.
    """

    most_entries: int = 6
    """
    How many entries an alarm may name; otherwise naming everything would find
    everything.
    """

    @cached_property
    def true_ends(self) -> list[frozenset[int]]:
        """
        The ends of everything that is wrong.
        """
        return [fault.ends for fault in self.everything]

    def judge_alarms(self, *, alarms: list[Alarm]) -> list[JudgedAlarm]:
        """
        :param alarms: The alarms in the order in which they were raised.
        :return: Each with its verdict.
        """
        judged, found = [], set()
        for alarm in alarms:
            named = tuple(
                fault for fault in self.planted if fault.ends <= alarm.entries
            )
            if len(alarm.entries) > self.most_entries:
                named, verdict = (), AlarmVerdict.TOO_LONG
            elif {fault.ends for fault in named} - found:
                verdict = AlarmVerdict.FINDS
            elif named:
                verdict = AlarmVerdict.AGAIN
            elif any(ends <= alarm.entries for ends in self.true_ends):
                verdict = AlarmVerdict.TRUE_ANYWAY
            else:
                verdict = AlarmVerdict.FALSE
            found |= {fault.ends for fault in named}
            judged.append(JudgedAlarm(alarm=alarm, verdict=verdict, faults=named))
        return judged

    def judge_faults(self, *, judged: list[JudgedAlarm]) -> list[JudgedFault]:
        """
        :param judged: What :meth:`judge_alarms` returned.
        :return: Each planted fault, with the first alarm that names its ends.
        """
        return [
            JudgedFault(
                fault=fault,
                alarm=next(
                    (one.alarm for one in judged if fault in one.faults),
                    None,
                ),
            )
            for fault in self.planted
        ]
