"""
Runs work that may go wrong, such as what a language model wrote, and reports what went
wrong instead of ending the whole program.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass

from typing_extensions import Generic, TypeVar

ResultT = TypeVar("ResultT")


@dataclass(kw_only=True, frozen=True)
class Attempt(Generic[ResultT]):
    """
    What came out of some work.
    """

    result: ResultT | None = None
    """
    What it returned, ``None`` when it went wrong.
    """

    error: BaseException | None = None
    """
    What was raised, ``None`` when nothing was.
    """

    @property
    def fault(self) -> str | None:
        """
        What went wrong in words, ``None`` when nothing did.
        """
        if self.error is None:
            return None
        return f"{type(self.error).__name__}: {self.error}"

    @classmethod
    def make(
        cls,
        *,
        work: Callable[[], ResultT],
        expected: type[BaseException] = BaseException,
    ) -> Attempt[ResultT]:
        """
        :param work: What is to be done.
        :param expected: What may go wrong; everything else is raised.
        :return: What came out of it, or what went wrong.
        """
        [found] = asyncio.run(cls.gather(work=work))
        if not isinstance(found, BaseException):
            return cls(result=found)
        if not isinstance(found, expected):
            raise found
        return cls(error=found)

    @staticmethod
    async def gather(*, work: Callable[[], ResultT]) -> list[ResultT | BaseException]:
        """
        :param work: What is to be done.
        :return: The one thing it returned or raised.
        """

        async def do() -> ResultT:
            """
            :return: What the work returns.
            """
            return work()

        return await asyncio.gather(do(), return_exceptions=True)
