"""
The database the runs of the atomic tasks are stored in.
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from experiments.orm.ormatic_interface import Base, StoredTaskRunDAO
from experiments.robocasa_atomic_tasks.exceptions import (
    NoStoredRun,
    UnknownStoredRunIdentifier,
)
from experiments.robocasa_atomic_tasks.stored_runs import StoredTaskRun
from krrood.ormatic.data_access_objects.helper import to_data_access_object
from krrood.ormatic.utils import create_engine

# %% the database


@dataclass
class TaskRunDatabase:
    """
    The stored runs of the atomic tasks.
    """

    session: Session
    """
    The session the database is used through.
    """

    @classmethod
    def connect(cls, uri: str) -> TaskRunDatabase:
        """
        :param uri: The URI of the database.
        :return: The database, with its tables created if they are missing.
        """
        engine = create_engine(uri)
        Base.metadata.create_all(engine)
        return cls(session=Session(engine))

    def add(self, run: StoredTaskRun) -> None:
        """
        Store a run.

        :param run: The run.
        """
        self.session.add(to_data_access_object(source_object=run))
        self.session.commit()

    def latest_run_of(self, task: str) -> StoredTaskRun:
        """
        :param task: The name of a task.
        :return: The run of the task stored last.
        :raises NoStoredRun: If no run of the task is stored.
        """
        query = (
            select(StoredTaskRunDAO)
            .where(StoredTaskRunDAO.task == task)
            .order_by(StoredTaskRunDAO.database_id.desc())
            .limit(1)
        )
        stored = self.session.scalars(query).first()
        if stored is None:
            raise NoStoredRun(task=task)
        return stored.from_data_access_object()

    def stored_run_listings(self) -> list[StoredRunListing]:
        """
        :return: Every stored run, in the order it was stored, without reading back its
            moments.
        """
        query = select(StoredTaskRunDAO).order_by(StoredTaskRunDAO.database_id)
        return [
            StoredRunListing(
                identifier=str(stored.database_id),
                task=stored.task,
                robot=stored.robot,
                environment=f"{stored.layout.name} {stored.style.name}",
            )
            for stored in self.session.scalars(query)
        ]

    def stored_run(self, *, identifier: str) -> StoredTaskRun:
        """
        :param identifier: The identifier :meth:`stored_run_listings` gives the run.
        :return: The run.
        :raises UnknownStoredRunIdentifier: If no stored run has the identifier.
        """
        stored = (
            self.session.get(StoredTaskRunDAO, int(identifier))
            if identifier.isdigit()
            else None
        )
        if stored is None:
            raise UnknownStoredRunIdentifier(identifier=identifier)
        return stored.from_data_access_object()


# %% listing the stored runs


@dataclass(kw_only=True)
class StoredRunListing:
    """
    One stored run, as a list of the stored runs names it.
    """

    identifier: str
    """
    The run's identifier in the database, which reads it back.
    """

    task: str
    """
    The name of the task performed.
    """

    robot: str
    """
    The robot that performed it.
    """

    environment: str
    """
    The kitchen layout and style it was performed in.
    """
